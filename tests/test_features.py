"""Stage 4 features. Each one is opt-in; with none enabled the agent must behave exactly as before."""

from __future__ import annotations

import re

import pytest

from bugfix_agent.agent import BugFixAgent, finish_from_text
from bugfix_agent.features import Features
from bugfix_agent.llm import Conversation, ToolSpec
from bugfix_agent.llm.openai_compat import OpenAICompatConversation
from bugfix_agent.prompts import NUDGE_NO_TOOL_CALL, REVIEW_BEFORE_FINISH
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


# -- edit_hints -----------------------------------------------------------------------

from bugfix_agent.llm import ToolCall
from bugfix_agent.tools import ToolExecutor, strip_line_numbers

# What the model really sent in a benchmark run: text copied from read_file, line numbers included.
NUMBERED_OLD = "   25| def bulk_discount_rate(quantity: int) -> float:\n   26|     for min_qty, rate in BULK_TIERS:\n   27|         if quantity > min_qty:\n"
NUMBERED_NEW = "   25| def bulk_discount_rate(quantity: int) -> float:\n   26|     for min_qty, rate in BULK_TIERS:\n   27|         if quantity >= min_qty:\n"


def edit(executor, old, new):
    return executor.execute(ToolCall("1", "edit_file", {"path": "pricing/cart.py", "old_text": old, "new_text": new}))


def test_strip_line_numbers():
    assert strip_line_numbers("   5| a\n   6| \n   7|   b\n") == "a\n\n  b\n"
    assert strip_line_numbers("a = 1\n") is None  # nothing to strip
    assert strip_line_numbers("   5| a\nb\n") is None  # only some lines numbered: leave it alone


def test_edit_hints_off_by_default():
    with LocalSandbox(EXAMPLE) as sb:
        result = edit(ToolExecutor(sb), NUMBERED_OLD, NUMBERED_NEW)
    assert result.is_error and "not found" in result.content


def test_edit_hints_removes_copied_line_numbers():
    with LocalSandbox(EXAMPLE) as sb:
        result = edit(ToolExecutor(sb, fix_line_numbers=True), NUMBERED_OLD, NUMBERED_NEW)
        assert not result.is_error
        assert result.content.startswith("Note: your edit included read_file's line numbers")
        text = sb.read_file("pricing/cart.py")
    assert "if quantity >= min_qty:" in text
    assert not re.search(r"^ *\d+\| ", text, re.M)  # no line numbers written into the file


def test_edit_hints_explains_when_still_not_found():
    with LocalSandbox(EXAMPLE) as sb:
        result = edit(ToolExecutor(sb, fix_line_numbers=True), "   9| nothing like this\n", "x")
    assert result.is_error and "line numbers that read_file shows" in result.content


def test_agent_wires_edit_hints():
    result, conv, _ = run([[("edit_file", {"path": "pricing/cart.py", "old_text": NUMBERED_OLD, "new_text": NUMBERED_NEW})], [DONE]],
                          Features(edit_hints=True))
    assert not conv.tool_results[0][0].is_error


# -- context limit ----------------------------------------------------------------------

def test_request_too_large_is_a_failure_not_a_retry():
    class TooBig(Exception):
        status_code = 413

    class Overflowing(ScriptedConversation):
        def next_turn(self):
            raise TooBig("Request too large for model in organization `org_abc123` on tokens per minute")

    with LocalSandbox(EXAMPLE) as sb:
        result = BugFixAgent(lambda s, t: Overflowing([]), sb).run(ISSUE, TEST_CMD)
    assert result.status == "context_limit"


# -- finish written as text --------------------------------------------------------------
# Not a feature: gpt-oss often writes its finish as a plain reply instead of calling the
# tool, so the agent accepts that in every variant.

TEXT_DONE = '{"success": true, "summary": "fixed the tier check"}'


def test_text_finish_is_accepted():
    result, conv, _ = run([[FIX], TEXT_DONE])
    assert result.status == "finished" and result.steps == 2
    assert result.claimed_success and result.summary == "fixed the tier check"
    assert result.interventions == {"text_finishes": 1}
    assert NUDGE_NO_TOOL_CALL not in conv.user_messages


def test_text_finish_goes_through_review():
    result, conv, _ = run([[FIX], TEXT_DONE, TEXT_DONE], Features(review=True))
    assert conv.user_messages[-1] == REVIEW_BEFORE_FINISH
    assert result.status == "finished" and result.steps == 3
    assert result.interventions == {"reviews": 1, "text_finishes": 2}


def test_text_finish_goes_through_the_gate():
    result, conv, _ = run([TEXT_DONE, [FIX], TEXT_DONE], Features(gate=True))
    assert conv.user_messages[1].startswith("[harness] Not finished")
    assert result.status == "finished" and result.steps == 3
    assert result.interventions == {"gate_rejections": 1, "text_finishes": 2}


def test_other_text_is_still_nudged():
    result, conv, _ = run(["I think that's it.", [DONE]])
    assert conv.user_messages[1] == NUDGE_NO_TOOL_CALL
    assert result.status == "finished" and result.steps == 2 and result.interventions == {}


@pytest.mark.parametrize("text, ok", [
    (TEXT_DONE, True),
    ('```json\n{"success": false, "summary": "could not reproduce"}\n```', True),
    ('  {"summary": "done", "success": true}\n', True),
    ('{"success": "yes", "summary": "done"}', False),               # success not a boolean
    ('{"success": true}', False),                                   # no summary
    ('{"success": true, "summary": "done", "patch": "..."}', False),  # extra key
    ('Done! {"success": true, "summary": "done"}', False),          # prose around it
    ('[{"success": true, "summary": "done"}]', False),
])
def test_finish_from_text(text, ok):
    assert (finish_from_text(text) is not None) == ok
