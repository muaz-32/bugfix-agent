"""Where the agent's commands run.

DockerSandbox is the real one: each task gets a fresh container with a copy of
the repo, resource limits, and no network once setup is done.
LocalSandbox runs on your machine in a temp copy; it's for unit tests and
debugging only, because model-written commands run directly on the host.
"""

from __future__ import annotations

import os
import posixpath
import shutil
import subprocess
import sys
import tempfile
import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path

IGNORED_DIRS = {".git", "__pycache__", ".pytest_cache", ".venv", "venv", "node_modules", ".mypy_cache"}

SANDBOX_IMAGE = "bugfix-agent-sandbox:py3.12"
SANDBOX_DOCKERFILE = """\
FROM python:3.12-slim
RUN apt-get update \\
 && apt-get install -y --no-install-recommends git \\
 && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir pytest
WORKDIR /workspace
"""


class SandboxError(Exception):
    pass


@dataclass
class ExecResult:
    exit_code: int
    output: str  # stdout and stderr combined
    timed_out: bool = False


def normalize_path(path: str | None) -> str:
    """Turn a model-supplied path into a safe path relative to the repo root."""
    p = (path or ".").strip() or "."
    if p == "/workspace" or p.startswith("/workspace/"):
        p = p[len("/workspace"):].lstrip("/") or "."
    norm = posixpath.normpath(p)
    if norm.startswith("/") or norm == ".." or norm.startswith("../"):
        raise SandboxError(f"Path {path!r} is outside the repository.")
    return norm


class Sandbox(ABC):
    def __enter__(self) -> "Sandbox":
        self.start()
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    @abstractmethod
    def start(self) -> None: ...

    @abstractmethod
    def close(self) -> None: ...

    @abstractmethod
    def exec(self, command: str, timeout: int = 120) -> ExecResult:
        """Run a bash command from the repo root."""

    @abstractmethod
    def read_file(self, path: str) -> str: ...

    @abstractmethod
    def write_file(self, path: str, content: str) -> None: ...

    @abstractmethod
    def export(self, dest: Path) -> None:
        """Copy the current workspace contents into `dest` (an empty directory)."""


def _wrap_timeout(command: str, timeout: int) -> list[str]:
    # coreutils `timeout` kills the whole command tree; exit code 124 means it fired.
    return ["timeout", "-k", "5", str(timeout), "bash", "-c", command]


class DockerSandbox(Sandbox):
    def __init__(
        self,
        repo: Path,
        *,
        setup_cmd: str | None = None,
        image: str = SANDBOX_IMAGE,
        memory: str = "2g",
        cpus: str = "2",
    ) -> None:
        self.repo = Path(repo).resolve()
        self.setup_cmd = setup_cmd
        self.image = image
        self.memory = memory
        self.cpus = cpus
        self.name = f"bugfix-agent-{uuid.uuid4().hex[:10]}"
        self._started = False

    # -- helpers --------------------------------------------------------
    @staticmethod
    def _docker(*args: str, input: bytes | None = None, timeout: int | None = 300) -> subprocess.CompletedProcess:
        try:
            return subprocess.run(["docker", *args], input=input, capture_output=True, timeout=timeout)
        except FileNotFoundError as e:
            raise SandboxError("Docker is not installed or not on PATH.") from e

    @classmethod
    def check_available(cls) -> None:
        r = cls._docker("info", "--format", "{{.ServerVersion}}", timeout=30)
        if r.returncode != 0:
            err = r.stderr.decode(errors="replace").strip()
            hint = ""
            if "permission denied" in err:
                hint = (
                    "\nYour user can't talk to Docker. Run:\n"
                    "  sudo usermod -aG docker $USER\n"
                    "then log out and back in (or run `newgrp docker` in this shell)."
                )
            raise SandboxError(f"Docker is not reachable: {err}{hint}")

    @classmethod
    def ensure_image(cls, image: str = SANDBOX_IMAGE) -> None:
        if cls._docker("image", "inspect", image, timeout=60).returncode == 0:
            return
        r = cls._docker("build", "-t", image, "-", input=SANDBOX_DOCKERFILE.encode(), timeout=900)
        if r.returncode != 0:
            raise SandboxError("Building the sandbox image failed:\n" + r.stderr.decode(errors="replace")[-3000:])

    # -- lifecycle ------------------------------------------------------
    def start(self) -> None:
        self.check_available()
        self.ensure_image(self.image)
        network = "bridge" if self.setup_cmd else "none"
        r = self._docker(
            "run", "-d", "--name", self.name,
            "--network", network,
            "--memory", self.memory, "--cpus", self.cpus, "--pids-limit", "512",
            "-w", "/workspace",
            self.image, "sleep", "infinity",
        )
        if r.returncode != 0:
            raise SandboxError("Could not start container: " + r.stderr.decode(errors="replace"))
        self._started = True

        r = self._docker("cp", f"{self.repo}/.", f"{self.name}:/workspace")
        if r.returncode != 0:
            raise SandboxError("Could not copy repo into container: " + r.stderr.decode(errors="replace"))

        if self.setup_cmd:
            res = self.exec(self.setup_cmd, timeout=900)
            if res.exit_code != 0:
                raise SandboxError(f"Setup command failed (exit {res.exit_code}):\n{res.output[-3000:]}")
            # Cut the network before the agent gets control.
            self._docker("network", "disconnect", "bridge", self.name)

    def close(self) -> None:
        if self._started:
            self._docker("rm", "-f", self.name, timeout=60)
            self._started = False

    # -- operations -----------------------------------------------------
    def exec(self, command: str, timeout: int = 120) -> ExecResult:
        try:
            r = subprocess.run(
                ["docker", "exec", "-w", "/workspace", self.name, *_wrap_timeout(command, timeout)],
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                timeout=timeout + 30,
            )
        except subprocess.TimeoutExpired:
            return ExecResult(124, f"Command timed out after {timeout}s.", timed_out=True)
        return ExecResult(r.returncode, r.stdout.decode(errors="replace"), timed_out=r.returncode == 124)

    def read_file(self, path: str) -> str:
        rel = normalize_path(path)
        r = self._docker("exec", self.name, "cat", "--", f"/workspace/{rel}", timeout=60)
        if r.returncode != 0:
            raise FileNotFoundError(r.stderr.decode(errors="replace").strip() or f"Cannot read {rel}")
        return r.stdout.decode(errors="replace")

    def write_file(self, path: str, content: str) -> None:
        rel = normalize_path(path)
        script = 'mkdir -p "$(dirname "$1")" && cat > "$1"'
        r = self._docker(
            "exec", "-i", self.name, "sh", "-c", script, "sh", f"/workspace/{rel}",
            input=content.encode(), timeout=60,
        )
        if r.returncode != 0:
            raise OSError(r.stderr.decode(errors="replace").strip() or f"Cannot write {rel}")

    def export(self, dest: Path) -> None:
        r = self._docker("cp", f"{self.name}:/workspace/.", str(dest))
        if r.returncode != 0:
            raise SandboxError("Could not copy workspace out: " + r.stderr.decode(errors="replace"))


class LocalSandbox(Sandbox):
    """Runs in a temp copy of the repo on the host. NOT isolated: tests/debugging only."""

    def __init__(self, repo: Path, *, setup_cmd: str | None = None) -> None:
        self.repo = Path(repo).resolve()
        self.setup_cmd = setup_cmd
        self._tmp: tempfile.TemporaryDirectory | None = None
        self.root: Path | None = None

    def start(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="bugfix-agent-")
        self.root = Path(self._tmp.name) / "workspace"
        shutil.copytree(self.repo, self.root, ignore=shutil.ignore_patterns(*IGNORED_DIRS - {".git"}))
        if self.setup_cmd:
            res = self.exec(self.setup_cmd, timeout=900)
            if res.exit_code != 0:
                raise SandboxError(f"Setup command failed (exit {res.exit_code}):\n{res.output[-3000:]}")

    def close(self) -> None:
        if self._tmp:
            self._tmp.cleanup()
            self._tmp = None

    def _abs(self, path: str) -> Path:
        assert self.root is not None, "sandbox not started"
        return self.root / normalize_path(path)

    def exec(self, command: str, timeout: int = 120) -> ExecResult:
        assert self.root is not None, "sandbox not started"
        env = dict(os.environ)
        # Make `python`/`pytest` resolve to the interpreter running the agent.
        env["PATH"] = f"{Path(sys.executable).parent}{os.pathsep}{env.get('PATH', '')}"
        try:
            r = subprocess.run(
                _wrap_timeout(command, timeout),
                cwd=self.root,
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                timeout=timeout + 30,
            )
        except subprocess.TimeoutExpired:
            return ExecResult(124, f"Command timed out after {timeout}s.", timed_out=True)
        return ExecResult(r.returncode, r.stdout.decode(errors="replace"), timed_out=r.returncode == 124)

    def read_file(self, path: str) -> str:
        return self._abs(path).read_text(errors="replace")

    def write_file(self, path: str, content: str) -> None:
        target = self._abs(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content)

    def export(self, dest: Path) -> None:
        assert self.root is not None, "sandbox not started"
        shutil.copytree(self.root, dest, dirs_exist_ok=True)


def make_sandbox(kind: str, repo: Path, setup_cmd: str | None = None) -> Sandbox:
    if kind == "docker":
        return DockerSandbox(repo, setup_cmd=setup_cmd)
    if kind == "local":
        return LocalSandbox(repo, setup_cmd=setup_cmd)
    raise ValueError(f"Unknown sandbox kind: {kind}")
