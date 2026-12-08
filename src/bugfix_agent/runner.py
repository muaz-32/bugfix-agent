"""Run one task end to end: sandbox → agent → independent test check → patch → saved artifacts."""

from __future__ import annotations

import json
import tempfile
import time
import uuid
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Callable

from rich.console import Console

from .agent import AgentResult, BugFixAgent
from .features import Features
from .llm import ConversationFactory
from .patch import diff_trees
from .sandbox import Sandbox, make_sandbox

# Runs inside the sandbox after the agent finishes and the patch is captured.
PostCheck = Callable[[Sandbox], dict[str, Any]]


@dataclass
class RunReport:
    repo: str
    model: str
    sandbox: str
    agent: AgentResult
    tests_passed: bool | None  # checked by the harness, not by trusting the agent
    test_output: str
    patch: str
    run_dir: str
    checks: dict[str, Any] | None = None  # results of a post-run check (e.g. hidden tests)
    features: list[str] | None = None


def run_task(
    *,
    repo: Path,
    issue: str,
    factory: ConversationFactory,
    model_label: str,
    test_cmd: str | None = None,
    setup_cmd: str | None = None,
    sandbox_kind: str = "docker",
    max_steps: int = 40,
    runs_dir: Path = Path("runs"),
    console: Console | None = None,
    verify_tests: bool = True,
    post_check: PostCheck | None = None,
    features: Features = Features(),
) -> RunReport:
    console = console or Console(quiet=True)
    repo = repo.resolve()
    run_dir = runs_dir / f"{time.strftime('%Y%m%d-%H%M%S')}-{repo.name}"
    while run_dir.exists():  # two runs in the same second
        run_dir = run_dir.with_name(f"{run_dir.name}-{uuid.uuid4().hex[:4]}")
    run_dir.mkdir(parents=True)

    with make_sandbox(sandbox_kind, repo, setup_cmd) as sandbox:
        agent = BugFixAgent(factory, sandbox, max_steps=max_steps, console=console, features=features)
        result = agent.run(issue, test_cmd)

        tests_passed, test_output = None, ""
        if test_cmd and verify_tests:
            console.rule("[bold]Verifying with the test suite", style="grey50")
            check = sandbox.exec(test_cmd, timeout=600)
            tests_passed = check.exit_code == 0
            test_output = check.output

        with tempfile.TemporaryDirectory() as tmp:
            after = Path(tmp) / "after"
            after.mkdir()
            sandbox.export(after)
            patch = diff_trees(repo, after)

        # After the patch is captured, so injected files never appear in it.
        checks = post_check(sandbox) if post_check else None

    report = RunReport(
        repo=str(repo),
        model=model_label,
        sandbox=sandbox_kind,
        agent=result,
        tests_passed=tests_passed,
        test_output=test_output,
        patch=patch,
        run_dir=str(run_dir),
        checks=checks,
        features=features.enabled,
    )

    (run_dir / "patch.diff").write_text(patch)
    (run_dir / "trajectory.json").write_text(json.dumps(result.trajectory, indent=2, ensure_ascii=False))
    summary = asdict(report)
    summary["agent"].pop("trajectory")
    summary.pop("patch")
    summary["test_output"] = test_output[-5000:]
    (run_dir / "result.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False))
    return report
