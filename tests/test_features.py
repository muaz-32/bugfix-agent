"""Stage 4 features. Each one is opt-in; with none enabled the agent must behave exactly as before."""

from __future__ import annotations

import pytest

from bugfix_agent.agent import BugFixAgent
from bugfix_agent.features import Features
from bugfix_agent.llm import Conversation, ToolSpec
from bugfix_agent.llm.openai_compat import OpenAICompatConversation
from bugfix_agent.prompts import REVIEW_BEFORE_FINISH
from bugfix_agent.sandbox import LocalSandbox
from bugfix_agent.tools import TOOL_SPECS

from test_agent import EXAMPLE, ISSUE, TEST_CMD, ScriptedConversation

FIX = ("edit_file", {"path": "pricing/cart.py", "old_text": "if quantity > min_qty:", "new_text": "if quantity >= min_qty:"})
DONE = ("finish", {"summary": "fixed", "success": True})
GIVE_UP = ("finish", {"summary": "can't", "success": False})


def run(script, features=Features(), test_cmd=TEST_CMD, max_steps=20):
    conv = ScriptedConversation(script)
    seen = {}

    def factory(system: str, tools: list[ToolSpec]) -> Conversation:
        seen["tools"] = [t.name for t in tools]
        return conv

    with LocalSandbox(EXAMPLE) as sb:
        result = BugFixAgent(factory, sb, features=features, max_steps=max_steps).run(ISSUE, test_cmd)
    return result, conv, seen["tools"]


# -- parsing ------------------------------------------------------------------

def test_parse_and_labels():
    assert Features.parse("").label == "baseline"
    assert Features.parse("baseline").enabled == []
    assert Features.parse("all").label == "all-features"
    assert Features.parse(" gate, outline ").label == "gate+outline"
    with pytest.raises(ValueError, match="Unknown feature"):
        Features.parse("gate,turbo")


# -- baseline is unchanged ----------------------------------------------------------

def test_baseline_is_unchanged():
    result, conv, tools = run([[DONE]])  # finish straight away, tests still failing
    assert tools == [t.name for t in TOOL_SPECS]  # no outline tool
    assert "<test_output>" not in conv.user_messages[0]  # no pre-run
    assert result.status == "finished" and result.steps == 1  # no review, no gate
    assert result.interventions == {}


# -- prerun ---------------------------------------------------------------------------

def test_prerun_puts_test_output_in_the_task():
    _, conv, _ = run([[DONE]], Features(prerun=True))
    task = conv.user_messages[0]
    assert "<test_output>" in task and "[exit code 1]" in task
    assert "test_bulk_tiers_start_at_their_minimum" in task


# -- review ---------------------------------------------------------------------------

def test_review_asks_once_before_finishing():
    result, conv, _ = run([[FIX], [DONE], [DONE]], Features(review=True))
    assert conv.tool_results[1][0].content == REVIEW_BEFORE_FINISH
    assert result.status == "finished" and result.steps == 3
    assert result.interventions == {"reviews": 1}


def test_giving_up_is_never_blocked():
    result, _, _ = run([[GIVE_UP]], Features(review=True, gate=True))
    assert result.status == "finished" and not result.claimed_success and result.steps == 1


# -- gate -----------------------------------------------------------------------------

def test_gate_rejects_finish_while_tests_fail():
    result, conv, _ = run([[DONE], [FIX], [DONE]], Features(gate=True))
    rejection = conv.tool_results[0][0].content
    assert rejection.startswith("[harness] Not finished") and "failed" in rejection
    assert result.status == "finished" and result.steps == 3
    assert result.interventions == {"gate_rejections": 1}


def test_gate_sees_edits_made_in_the_same_turn():
    result, _, _ = run([[FIX, DONE]], Features(gate=True))
    assert result.status == "finished" and result.steps == 1 and result.interventions == {}


def test_gate_gives_up_after_two_rejections():
    result, _, _ = run([[DONE], [DONE], [DONE]], Features(gate=True))
    assert result.status == "finished" and result.steps == 3
    assert result.interventions == {"gate_rejections": 2}


def test_gate_needs_a_test_command():
    result, _, _ = run([[DONE]], Features(gate=True), test_cmd=None)
    assert result.steps == 1


# -- outline --------------------------------------------------------------------------

def test_outline_tool_is_offered_and_works():
    result, conv, tools = run([[("outline", {"path": "pricing"})], [DONE]], Features(outline=True))
    assert "outline" in tools
    out = conv.tool_results[0][0].content
    assert "pricing/cart.py" in out and "def bulk_discount_rate(quantity)" in out
    assert "class LineItem" in out


# -- trim -----------------------------------------------------------------------------

def test_trim_shortens_only_old_long_outputs():
    conv = OpenAICompatConversation("sys", TOOL_SPECS, model="m", base_url="http://test", api_key="k")
    for i in range(6):
        conv._messages.append({"role": "assistant", "content": "", "tool_calls": [
            {"id": f"t{i}", "type": "function", "function": {"name": "read_file", "arguments": "{}"}}]})
        conv._messages.append({"role": "tool", "tool_call_id": f"t{i}", "content": "x" * 2000 if i != 1 else "short"})
    conv.compact(keep_last=2)
    tool_msgs = [m for m in conv._messages if m["role"] == "tool"]
    assert [len(m["content"]) < 500 for m in tool_msgs] == [True, True, True, True, False, False]
    assert tool_msgs[1]["content"] == "short"
    assert "trimmed to save space" in tool_msgs[0]["content"]
    assert all(set(m) == {"role", "tool_call_id", "content"} for m in tool_msgs)  # nothing extra sent to the API
    before = tool_msgs[0]["content"]
    conv.compact(keep_last=2)
    assert tool_msgs[0]["content"] == before  # trimming twice doesn't stack notes


def test_trim_runs_in_the_agent_loop():
    calls = []

    class Recording(ScriptedConversation):
        def compact(self, keep_last):
            calls.append(keep_last)

    conv = Recording([[("list_files", {})], [DONE]])
    with LocalSandbox(EXAMPLE) as sb:
        BugFixAgent(lambda s, t: conv, sb, features=Features(trim=True)).run(ISSUE, TEST_CMD)
    assert calls == [4, 4]
