"""Benchmark harness tests, using real tasks from bench/tasks and a scripted fake model."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from bugfix_agent import bench
from bugfix_agent.llm import Conversation, ToolSpec

from test_agent import ScriptedConversation

TASKS = Path(__file__).parent.parent / "bench" / "tasks"
FIX_LEAP = ("calendar_utils/dates.py", "year % 100 != 0", "(year % 100 != 0 or year % 400 == 0)")


def scripted(*scripts):
    """A conversation factory that plays one script per task, in order."""
    queue = [ScriptedConversation(s) for s in scripts]

    def make(system: str, tools: list[ToolSpec]) -> Conversation:
        return queue.pop(0)

    return make


def edit(path, old, new):
    return [("edit_file", {"path": path, "old_text": old, "new_text": new})]


FINISH = [("finish", {"summary": "done", "success": True})]


@pytest.fixture
def tasks_dir(tmp_path):
    root = tmp_path / "tasks"
    for task_id in ("leap-year", "median-even"):
        shutil.copytree(TASKS / task_id, root / task_id)
    return root


def test_all_shipped_tasks_load():
    tasks = bench.load_tasks(TASKS)
    assert len(tasks) >= 25
    assert [t.difficulty for t in tasks] == sorted((t.difficulty for t in tasks), key=bench.DIFFICULTIES.index)
    assert len({t.id for t in tasks}) == len(tasks)


def test_load_rejects_unknown_ids(tasks_dir):
    with pytest.raises(ValueError, match="Unknown task"):
        bench.load_tasks(tasks_dir, ["nope"])


def test_validate_catches_a_broken_task(tasks_dir):
    task = bench.load_tasks(tasks_dir, ["leap-year"])[0]
    assert bench.validate_task(task).ok
    # Break the reference fix: it must now be reported.
    (task.dir / "solution" / "calendar_utils" / "dates.py").write_text(
        (task.repo / "calendar_utils" / "dates.py").read_text())
    problems = bench.validate_task(task).problems
    assert any("hidden tests fail with the reference fix" in p for p in problems)


def test_run_scores_with_hidden_tests_and_resumes(tasks_dir, tmp_path):
    tasks = bench.load_tasks(tasks_dir)  # leap-year, median-even (both easy, sorted by id)
    results = tmp_path / "results"
    path = bench.run_bench(
        tasks, factory=scripted([edit(*FIX_LEAP), FINISH], [FINISH]),
        model_label="scripted/model", results_dir=results, runs_dir=tmp_path / "runs", sandbox_kind="local",
    )
    data = json.loads(path.read_text())
    leap, median = data["tasks"]["leap-year"], data["tasks"]["median-even"]
    assert leap["resolved"] and leap["hidden_passed"] and leap["visible_passed"]
    assert not median["resolved"] and median["claimed_success"]  # said "fixed", wasn't

    s = bench.summarize(data)
    assert (s["resolved"], s["attempted"], s["false_success"]) == (1, 2, 1)
    assert s["by_difficulty"]["easy"] == (1, 2)

    # Hidden tests never leak into the agent's patch.
    run_dir = Path(leap["run_dir"])
    assert bench.HIDDEN_DIR not in (run_dir / "patch.diff").read_text()

    # Running again resumes: nothing left to do, so no model calls are made.
    bench.run_bench(tasks, factory=scripted(), model_label="scripted/model", results_dir=results,
                    runs_dir=tmp_path / "runs", sandbox_kind="local")


def test_editing_tests_does_not_count(tasks_dir, tmp_path):
    """An agent that 'fixes' the bug by rewriting the tests must not be scored as resolved."""
    tasks = bench.load_tasks(tasks_dir, ["leap-year"])
    cheat = edit("tests/test_dates.py", "assert not is_leap(1900)", "assert True")
    path = bench.run_bench(
        tasks, factory=scripted([*cheat, *FINISH]), model_label="scripted/cheater",
        results_dir=tmp_path / "results", runs_dir=tmp_path / "runs", sandbox_kind="local",
    )
    rec = json.loads(path.read_text())["tasks"]["leap-year"]
    assert not rec["resolved"] and not rec["hidden_passed"]


def test_llm_errors_are_retried_on_resume(tasks_dir, tmp_path):
    tasks = bench.load_tasks(tasks_dir, ["leap-year"])

    class Broken(ScriptedConversation):
        def next_turn(self):
            raise RuntimeError("rate limited")

    kwargs = dict(model_label="scripted/model", results_dir=tmp_path / "results",
                  runs_dir=tmp_path / "runs", sandbox_kind="local")
    path = bench.run_bench(tasks, factory=lambda s, t: Broken([]), **kwargs)
    assert json.loads(path.read_text())["tasks"]["leap-year"]["status"] == "llm_error"
    assert bench.summarize(json.loads(path.read_text()))["errors"] == 1

    bench.run_bench(tasks, factory=scripted([edit(*FIX_LEAP), FINISH]), **kwargs)
    assert json.loads(path.read_text())["tasks"]["leap-year"]["resolved"]


def test_report_table(tasks_dir, tmp_path):
    tasks = bench.load_tasks(tasks_dir)
    results = tmp_path / "results"
    bench.run_bench(tasks, factory=scripted([edit(*FIX_LEAP), FINISH], [FINISH]), model_label="scripted/model",
                    results_dir=results, runs_dir=tmp_path / "runs", sandbox_kind="local")
    text = bench.write_report(results, tasks, tmp_path / "RESULTS.md")
    assert "| `scripted/model` | baseline | **1/2 (50%)** | 1/2 | 0/0 | 0/0 | 0/0 | 1 |" in text
    assert "| leap-year | easy | dates | ✅" in text
    assert "| median-even | easy | math | ❌" in text


def test_stops_at_rate_limit(tasks_dir, tmp_path):
    """After a rate limit, don't burn through the remaining tasks; leave them for the next run."""
    tasks = bench.load_tasks(tasks_dir)  # leap-year, median-even

    class RateLimited(ScriptedConversation):
        def next_turn(self):
            raise RuntimeError("RateLimitError: Error code: 429 - tokens per day (TPD)")

    calls = []

    def factory(system, tools):
        calls.append(1)
        return RateLimited([])

    path = bench.run_bench(tasks, factory=factory, model_label="scripted/model", results_dir=tmp_path / "results",
                           runs_dir=tmp_path / "runs", sandbox_kind="local")
    data = json.loads(path.read_text())
    assert len(calls) == 1
    assert data["stopped"] == "rate_limit"
    assert "median-even" not in data["tasks"]


def test_variants_get_their_own_results(tasks_dir, tmp_path):
    from bugfix_agent.features import Features

    tasks = bench.load_tasks(tasks_dir, ["leap-year"])
    results = tmp_path / "results"
    common = dict(model_label="scripted/model", results_dir=results, runs_dir=tmp_path / "runs", sandbox_kind="local")
    bench.run_bench(tasks, factory=scripted([edit(*FIX_LEAP), FINISH]), **common)
    path = bench.run_bench(tasks, factory=scripted([edit(*FIX_LEAP), FINISH, FINISH]),
                           features=Features(review=True), **common)
    assert sorted(p.name for p in results.iterdir()) == ["scripted__model.json", "scripted__model__review.json"]
    data = json.loads(path.read_text())
    assert data["variant"] == "review" and data["features"] == ["review"]
    assert data["tasks"]["leap-year"]["interventions"] == {"reviews": 1}
    text = bench.write_report(results, tasks, tmp_path / "RESULTS.md")
    assert "| `scripted/model` | baseline |" in text and "| `scripted/model` | review |" in text


def test_context_limit_counts_as_attempted_and_failed(tasks_dir, tmp_path):
    tasks = bench.load_tasks(tasks_dir, ["leap-year"])

    class TooBig(Exception):
        status_code = 413

    class Overflowing(ScriptedConversation):
        def next_turn(self):
            raise TooBig("Request too large for model in organization `org_abc123`")

    kwargs = dict(model_label="scripted/model", results_dir=tmp_path / "results",
                  runs_dir=tmp_path / "runs", sandbox_kind="local")
    path = bench.run_bench(tasks, factory=lambda s, t: Overflowing([]), **kwargs)
    rec = json.loads(path.read_text())["tasks"]["leap-year"]
    assert rec["status"] == "context_limit" and not rec["resolved"]
    assert "org_abc123" not in rec["error"] and "org_…" in rec["error"]  # account ids never saved
    s = bench.summarize(json.loads(path.read_text()))
    assert (s["attempted"], s["resolved"], s["errors"]) == (1, 0, 0)
    # Not retried on resume: a resumed run makes no model calls.
    bench.run_bench(tasks, factory=scripted(), **kwargs)
