"""End-to-end tests of the agent loop with a scripted fake model (no API calls)."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

from bugfix_agent.llm import Conversation, ModelTurn, ToolCall, ToolResult, ToolSpec
from bugfix_agent.runner import run_task
from bugfix_agent.sandbox import DockerSandbox, LocalSandbox, SandboxError, normalize_path
from bugfix_agent.tools import ToolExecutor

EXAMPLE = Path(__file__).parent.parent / "examples" / "pricing_bug"
ISSUE = (EXAMPLE / "ISSUE.md").read_text()
TEST_CMD = "python -m pytest -q"


class ScriptedConversation(Conversation):
    """Plays back a fixed list of tool calls and records what the agent sends back."""

    model = "scripted"

    def __init__(self, script: list[list[tuple[str, dict]] | str]):
        self.script = list(script)
        self.user_messages: list[str] = []
        self.tool_results: list[list[ToolResult]] = []

    def add_user_message(self, text: str) -> None:
        self.user_messages.append(text)

    def next_turn(self) -> ModelTurn:
        calls = self.script.pop(0)
        if isinstance(calls, str):  # a reply with text only, no tool call
            return ModelTurn(text=calls, tool_calls=[], stop_reason="end")
        n = len(self.tool_results)
        return ModelTurn(
            text="",
            tool_calls=[ToolCall(id=f"call_{n}_{i}", name=name, arguments=args) for i, (name, args) in enumerate(calls)],
            stop_reason="tool_use" if calls else "end",
        )

    def add_tool_results(self, results: list[ToolResult]) -> None:
        self.tool_results.append(results)


def factory_for(conv: ScriptedConversation):
    def make(system: str, tools: list[ToolSpec]) -> Conversation:
        assert "finish" in {t.name for t in tools}
        return conv

    return make


FIX_SCRIPT = [
    [("list_files", {})],
    [("read_file", {"path": "pricing/cart.py"})],
    [("run_command", {"command": TEST_CMD})],
    [("edit_file", {"path": "pricing/cart.py", "old_text": "if quantity > min_qty:", "new_text": "if quantity >= min_qty:"})],
    [("run_command", {"command": TEST_CMD})],
    [("finish", {"summary": "Tier check used > instead of >=.", "success": True})],
]


def test_agent_fixes_example_bug(tmp_path):
    conv = ScriptedConversation(FIX_SCRIPT)
    report = run_task(
        repo=EXAMPLE, issue=ISSUE, factory=factory_for(conv), model_label="scripted",
        test_cmd=TEST_CMD, sandbox_kind="local", runs_dir=tmp_path,
    )

    assert report.agent.status == "finished"
    assert report.agent.claimed_success
    assert report.tests_passed is True
    assert "-        if quantity > min_qty:" in report.patch
    assert "+        if quantity >= min_qty:" in report.patch
    # The first test run (before the fix) must have failed, the second passed.
    first_run, second_run = conv.tool_results[2][0].content, conv.tool_results[4][0].content
    assert first_run.startswith("[exit code 1]")
    assert second_run.startswith("[exit code 0]")
    # The original repo is untouched and artifacts were saved.
    assert "quantity > min_qty" in (EXAMPLE / "pricing" / "cart.py").read_text()
    run_dir = Path(report.run_dir)
    assert {p.name for p in run_dir.iterdir()} == {"patch.diff", "trajectory.json", "result.json"}


def test_harness_does_not_trust_the_agent(tmp_path):
    # The agent claims success without changing anything; the harness must report FAIL.
    conv = ScriptedConversation([[("finish", {"summary": "Fixed it!", "success": True})]])
    report = run_task(
        repo=EXAMPLE, issue=ISSUE, factory=factory_for(conv), model_label="scripted",
        test_cmd=TEST_CMD, sandbox_kind="local", runs_dir=tmp_path,
    )
    assert report.agent.claimed_success
    assert report.tests_passed is False
    assert report.patch == ""


def test_step_limit_and_idle_turns(tmp_path):
    conv = ScriptedConversation([[], [], []])  # three replies with no tool call
    report = run_task(
        repo=EXAMPLE, issue=ISSUE, factory=factory_for(conv), model_label="scripted",
        test_cmd=None, sandbox_kind="local", runs_dir=tmp_path,
    )
    assert report.agent.status == "no_tool_calls"
    assert len(conv.user_messages) == 3  # task prompt + two nudges

    conv = ScriptedConversation([[("list_files", {})]] * 3)
    report = run_task(
        repo=EXAMPLE, issue=ISSUE, factory=factory_for(conv), model_label="scripted",
        test_cmd=None, sandbox_kind="local", max_steps=3, runs_dir=tmp_path,
    )
    assert report.agent.status == "max_steps"
    assert "1 step(s) left" in conv.tool_results[1][-1].content


@pytest.mark.parametrize("bad", ["/etc/passwd", "../secret", "a/../../b"])
def test_paths_cannot_escape_repo(bad):
    with pytest.raises(SandboxError):
        normalize_path(bad)


def test_tool_errors_are_returned_to_the_model():
    with LocalSandbox(EXAMPLE) as sb:
        ex = ToolExecutor(sb)
        missing = ex.execute(ToolCall("1", "edit_file", {"path": "pricing/cart.py", "old_text": "nope", "new_text": "x"}))
        ambiguous = ex.execute(ToolCall("2", "edit_file", {"path": "pricing/cart.py", "old_text": "rate", "new_text": "x"}))
        bad_args = ex.execute(ToolCall("3", "read_file", {"wrong": 1}))
        escape = ex.execute(ToolCall("4", "read_file", {"path": "../../etc/passwd"}))
        unknown = ex.execute(ToolCall("5", "rm_rf", {}))
        timeout = ex.execute(ToolCall("6", "run_command", {"command": "sleep 5", "timeout_seconds": 1}))
    assert all(r.is_error for r in (missing, ambiguous, bad_args, escape, unknown))
    assert "not found" in missing.content
    assert "times" in ambiguous.content
    assert timeout.content.startswith("[TIMED OUT]")


def _docker_ok() -> bool:
    if not shutil.which("docker"):
        return False
    return subprocess.run(["docker", "info"], capture_output=True).returncode == 0


@pytest.mark.skipif(not _docker_ok(), reason="Docker daemon not reachable")
def test_agent_fixes_example_bug_in_docker(tmp_path):
    conv = ScriptedConversation(FIX_SCRIPT)
    report = run_task(
        repo=EXAMPLE, issue=ISSUE, factory=factory_for(conv), model_label="scripted",
        test_cmd=TEST_CMD, sandbox_kind="docker", runs_dir=tmp_path,
    )
    assert report.tests_passed is True
    assert "+        if quantity >= min_qty:" in report.patch
    with DockerSandbox(EXAMPLE) as sb:  # no network inside the sandbox
        assert sb.exec("python -c \"import urllib.request as u; u.urlopen('http://example.com', timeout=3)\"").exit_code != 0


def test_wrong_argument_names_get_a_helpful_error():
    with LocalSandbox(EXAMPLE) as sb:
        r = ToolExecutor(sb).execute(ToolCall("1", "read_file", {"path": "pricing/cart.py", "line_end": 5}))
    assert r.is_error
    assert "Unknown: line_end." in r.content
    assert "Valid arguments: path (required), start_line, end_line." in r.content
