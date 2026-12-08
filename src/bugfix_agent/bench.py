"""Benchmark: run the agent on many bugs and score it with tests it never sees.

Each task lives in bench/tasks/<id>/:

    task.json       id, title, difficulty, category
    issue.md        the bug report the agent gets
    repo/           the buggy project, with its normal (visible) tests
    hidden_tests/   tests that check the fix; the agent never sees them
    solution/       reference fix: files that replace their buggy versions

A task is *resolved* only when, after the agent finishes, the hidden tests pass
AND the original visible tests pass. Before checking, the harness puts the
original test files back, so the agent can't pass by editing tests.
"""

from __future__ import annotations

import json
import os
import re
import statistics
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from rich.console import Console

from .features import Features
from .llm import ConversationFactory
from .runner import run_task
from .sandbox import LocalSandbox, Sandbox, SandboxError

HIDDEN_DIR = "_hidden_tests"
DEFAULT_TEST_CMD = "python -m pytest -q -p no:cacheprovider"
DIFFICULTIES = ("easy", "medium", "hard", "expert")

# USD per million tokens (input, output). Free tiers cost nothing.
PRICES = {
    "anthropic/claude-opus-5-5": (4.00, 20.00),
    "anthropic/claude-sonnet-5-5": (2.00, 10.00),
    "anthropic/claude-haiku-5-5": (0.10, 0.50),
}


@dataclass
class Task:
    id: str
    title: str
    difficulty: str
    category: str
    dir: Path
    test_cmd: str = DEFAULT_TEST_CMD
    hidden_test_cmd: str = f"{DEFAULT_TEST_CMD} {HIDDEN_DIR}"

    @property
    def repo(self) -> Path:
        return self.dir / "repo"

    @property
    def issue(self) -> str:
        return (self.dir / "issue.md").read_text()

    def files(self, sub: str) -> list[tuple[str, str]]:
        """(relative path, text) for every file under dir/sub."""
        root = self.dir / sub
        return [
            (p.relative_to(root).as_posix(), p.read_text())
            for p in sorted(root.rglob("*"))
            if p.is_file() and "__pycache__" not in p.parts
        ]

    def visible_test_files(self) -> list[tuple[str, str]]:
        return [
            (rel, text) for rel, text in self.files("repo")
            if "tests" in rel.split("/")[:-1] or rel.rsplit("/", 1)[-1].startswith(("test_", "conftest"))
        ]


def load_tasks(root: Path, only: list[str] | None = None) -> list[Task]:
    tasks = []
    for meta_file in sorted(root.glob("*/task.json")):
        meta = json.loads(meta_file.read_text())
        task = Task(dir=meta_file.parent, **meta)
        if task.id != meta_file.parent.name:
            raise ValueError(f"{meta_file}: id {task.id!r} doesn't match its folder name")
        if task.difficulty not in DIFFICULTIES:
            raise ValueError(f"{meta_file}: difficulty must be one of {DIFFICULTIES}")
        tasks.append(task)
    if only:
        wanted = set(only)
        missing = wanted - {t.id for t in tasks}
        if missing:
            raise ValueError(f"Unknown task id(s): {', '.join(sorted(missing))}")
        tasks = [t for t in tasks if t.id in wanted]
    return sorted(tasks, key=lambda t: (DIFFICULTIES.index(t.difficulty), t.id))


def check_task(sandbox: Sandbox, task: Task) -> dict[str, Any]:
    """Restore the original tests, add the hidden ones, and run both."""
    for rel, text in task.visible_test_files():
        sandbox.write_file(rel, text)
    visible = sandbox.exec(task.test_cmd, timeout=600)
    for rel, text in task.files("hidden_tests"):
        sandbox.write_file(f"{HIDDEN_DIR}/{rel}", text)
    hidden = sandbox.exec(task.hidden_test_cmd, timeout=600)
    return {
        "visible_passed": visible.exit_code == 0,
        "hidden_passed": hidden.exit_code == 0,
        "visible_output": visible.output[-3000:],
        "hidden_output": hidden.output[-3000:],
    }


# -- validation: is the benchmark itself correct? ---------------------------------

@dataclass
class Validation:
    task: str
    problems: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.problems


def validate_task(task: Task) -> Validation:
    """Buggy code must fail the hidden tests; the reference fix must pass everything."""
    v = Validation(task.id)
    for name in ("issue.md", "repo", "hidden_tests", "solution"):
        if not (task.dir / name).exists():
            v.problems.append(f"missing {name}")
    if v.problems:
        return v

    with LocalSandbox(task.repo) as sb:
        buggy = check_task(sb, task)
    if not buggy["visible_passed"]:
        v.problems.append("visible tests fail on the buggy code (they should pass)")
    if buggy["hidden_passed"]:
        v.problems.append("hidden tests pass on the buggy code (they should fail)")

    with LocalSandbox(task.repo) as sb:
        for rel, text in task.files("solution"):
            sb.write_file(rel, text)
        fixed = check_task(sb, task)
    if not fixed["visible_passed"]:
        v.problems.append("visible tests fail with the reference fix:\n" + fixed["visible_output"][-800:])
    if not fixed["hidden_passed"]:
        v.problems.append("hidden tests fail with the reference fix:\n" + fixed["hidden_output"][-800:])
    return v


# -- running ---------------------------------------------------------------------

def slug(model_label: str, features: Features = Features()) -> str:
    base = model_label.replace("/", "__").replace(":", "_")
    # The baseline keeps the plain name, so results from before features existed still match.
    return base if not features.enabled else f"{base}__{features.label}"


def _load_results(path: Path) -> dict[str, Any]:
    if path.exists():
        return json.loads(path.read_text())
    return {"tasks": {}}


def _save_results(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    with os.fdopen(fd, "w") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    os.replace(tmp, path)  # never leave a half-written results file


RETRYABLE = {"llm_error", "sandbox_error"}


def _redact(text: str) -> str:
    """Provider error messages can include account identifiers; results files get published."""
    return re.sub(r"org_[A-Za-z0-9]+", "org_…", text)


def run_bench(
    tasks: list[Task],
    *,
    factory: ConversationFactory,
    model_label: str,
    results_dir: Path,
    runs_dir: Path,
    sandbox_kind: str = "docker",
    max_steps: int = 30,
    rerun: bool = False,
    console: Console | None = None,
    agent_console: Console | None = None,
    features: Features = Features(),
) -> Path:
    """Run every task, saving after each one. Re-running resumes where it stopped."""
    console = console or Console(quiet=True)
    path = results_dir / f"{slug(model_label, features)}.json"
    data = _load_results(path)
    data.update(model=model_label, variant=features.label, features=features.enabled,
                max_steps=max_steps, sandbox=sandbox_kind)
    data.pop("stopped", None)

    for i, task in enumerate(tasks, 1):
        prev = data["tasks"].get(task.id)
        if prev and not rerun and prev.get("status") not in RETRYABLE:
            console.print(f"[grey50]{i:>2}/{len(tasks)} {task.id}: already done, skipping[/]")
            continue

        console.print(f"[bold]{i:>2}/{len(tasks)} {task.id}[/] [grey50]({task.difficulty})[/] … ", end="")
        record: dict[str, Any] = {
            "difficulty": task.difficulty, "category": task.category, "finished_at": None,
        }
        try:
            report = run_task(
                repo=task.repo, issue=task.issue, factory=factory, model_label=model_label,
                test_cmd=task.test_cmd, sandbox_kind=sandbox_kind, max_steps=max_steps,
                runs_dir=runs_dir / slug(model_label, features), console=agent_console,
                verify_tests=False, post_check=lambda sb, t=task: check_task(sb, t), features=features,
            )
            a, c = report.agent, report.checks or {}
            resolved = bool(c.get("hidden_passed") and c.get("visible_passed"))
            record.update(
                status=a.status, resolved=resolved,
                hidden_passed=c.get("hidden_passed"), visible_passed=c.get("visible_passed"),
                claimed_success=a.claimed_success, steps=a.steps,
                input_tokens=a.input_tokens, output_tokens=a.output_tokens,
                duration_s=a.duration_s, patch_lines=report.patch.count("\n"),
                run_dir=report.run_dir,
                error=_redact(a.summary) if a.status in ("llm_error", "context_limit") else None,
                interventions=a.interventions,
            )
        except SandboxError as e:
            record.update(status="sandbox_error", resolved=False, error=_redact(str(e)))
        record["finished_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        data["tasks"][task.id] = record
        data["updated"] = record["finished_at"]
        _save_results(path, data)

        if record["status"] in RETRYABLE:
            console.print(f"[yellow]{record['status']}[/] {str(record.get('error'))[:120]}")
            if "RateLimitError" in str(record.get("error")):
                # Retrying the remaining tasks now would only burn through them with
                # the same error. Stop; re-running the command resumes from here.
                console.print(
                    "[yellow]Rate limit reached, so stopping here. Results so far are saved; "
                    "run the same command later to resume.[/yellow]"
                )
                data["stopped"] = "rate_limit"
                _save_results(path, data)
                break
        else:
            verdict = "[green]resolved[/]" if record["resolved"] else "[red]not resolved[/]"
            console.print(f"{verdict} [grey50]{record['steps']} steps, {record['duration_s']}s[/]")
    return path


# -- reporting -------------------------------------------------------------------

def summarize(data: dict[str, Any], task_ids: list[str] | None = None) -> dict[str, Any]:
    recs = {k: v for k, v in data["tasks"].items() if task_ids is None or k in task_ids}
    done = {k: v for k, v in recs.items() if v.get("status") not in RETRYABLE}
    resolved = [k for k, v in done.items() if v["resolved"]]
    by_diff = {}
    for d in DIFFICULTIES:
        ids = [k for k, v in done.items() if v["difficulty"] == d]
        by_diff[d] = (sum(done[k]["resolved"] for k in ids), len(ids))
    tin = sum(v.get("input_tokens", 0) for v in done.values())
    tout = sum(v.get("output_tokens", 0) for v in done.values())
    price = PRICES.get(data.get("model", ""))
    return {
        "model": data.get("model"),
        "variant": data.get("variant", "baseline"),
        "median_tokens": statistics.median(
            [v.get("input_tokens", 0) + v.get("output_tokens", 0) for v in done.values()]) if done else 0,
        "attempted": len(done),
        "errors": len(recs) - len(done),
        "resolved": len(resolved),
        "rate": len(resolved) / len(done) if done else 0.0,
        "by_difficulty": by_diff,
        "false_success": sum(1 for v in done.values() if v.get("claimed_success") and not v["resolved"]),
        "median_steps": statistics.median([v["steps"] for v in done.values()]) if done else 0,
        "median_seconds": statistics.median([v["duration_s"] for v in done.values()]) if done else 0,
        "tokens_in": tin,
        "tokens_out": tout,
        "cost_usd": (tin * price[0] + tout * price[1]) / 1e6 if price else 0.0,
        "free": price is None,
    }


def write_report(results_dir: Path, tasks: list[Task], out: Path) -> str:
    runs = [json.loads(p.read_text()) for p in sorted(results_dir.glob("*.json"))]
    ids = [t.id for t in tasks]
    counts = {d: sum(t.difficulty == d for t in tasks) for d in DIFFICULTIES}
    lines = [
        "# Benchmark results",
        "",
        f"{len(tasks)} bugs ({', '.join(f'{counts[d]} {d}' for d in DIFFICULTIES)}). "
        "A bug counts as **resolved** only if tests the agent never saw pass, "
        "and the project's original tests still pass.",
        "",
        "| Model | Variant | Resolved | " + " | ".join(d.title() for d in DIFFICULTIES)
        + " | Said \"fixed\" but wasn't | Median steps | Median time | Median tokens / bug | Cost |",
        "|---|---|---|" + "---|" * len(DIFFICULTIES) + "---|---|---|---|---|",
    ]
    for data in runs:
        s = summarize(data, ids)
        diff = [f"{s['by_difficulty'][d][0]}/{s['by_difficulty'][d][1]}" for d in DIFFICULTIES]
        cost = "free tier" if s["free"] else f"${s['cost_usd']:.2f}"
        not_run = len(ids) - s["attempted"]
        note = f" ({not_run} not run)" if not_run else ""
        lines.append(
            f"| `{s['model']}` | {s['variant']} | **{s['resolved']}/{s['attempted']} ({s['rate']:.0%})**{note} | "
            + " | ".join(diff)
            + f" | {s['false_success']} | {s['median_steps']:g} | {s['median_seconds']:.0f}s | "
            f"{s['median_tokens']:,.0f} | {cost} |"
        )
    lines += ["", "## Per task", "", "| Task | Difficulty | Category | " + " | ".join(
        f"`{d.get('model')}` {d.get('variant', 'baseline')}" for d in runs) + " |", "|---|---|---|" + "---|" * len(runs)]
    for t in tasks:
        cells = []
        for data in runs:
            r = data["tasks"].get(t.id)
            if not r or r.get("status") in RETRYABLE:
                cells.append("–")
            else:
                cells.append(("✅" if r["resolved"] else "❌") + f" {r['steps']} steps")
        lines.append(f"| {t.id} | {t.difficulty} | {t.category} | " + " | ".join(cells) + " |")
    lines += ["", "Regenerate with `bugfix-agent bench report`.", ""]
    text = "\n".join(lines)
    out.write_text(text)
    return text
