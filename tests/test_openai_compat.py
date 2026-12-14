"""The OpenAI-compatible backend, with the HTTP client stubbed out."""

from __future__ import annotations

import httpx2 as httpx
import pytest
from openai import BadRequestError
from openai.types.chat import ChatCompletion

from bugfix_agent.llm.openai_compat import MAX_TOOL_JSON_RETRIES, OpenAICompatConversation
from bugfix_agent.tools import TOOL_SPECS


def _tool_use_failed(generation: str = '{"name": "run_command", "arguments": {"command":"pytest -q"]}}') -> BadRequestError:
    body = {"error": {
        "message": "Failed to parse tool call arguments as JSON",
        "code": "tool_use_failed",
        "failed_generation": generation,
    }}
    response = httpx.Response(400, json=body, request=httpx.Request("POST", "http://test/chat/completions"))
    return BadRequestError("Error code: 400", response=response, body=body["error"])


def _completion(arguments: str) -> ChatCompletion:
    return ChatCompletion.model_validate({
        "id": "c1", "object": "chat.completion", "created": 0, "model": "m",
        "choices": [{
            "index": 0, "finish_reason": "tool_calls",
            "message": {"role": "assistant", "content": None, "tool_calls": [{
                "id": "t1", "type": "function",
                "function": {"name": "run_command", "arguments": arguments},
            }]},
        }],
        "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
    })


class _StubCompletions:
    def __init__(self, outcomes):
        self.outcomes = list(outcomes)
        self.calls = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        out = self.outcomes.pop(0)
        if isinstance(out, Exception):
            raise out
        return out


def _conversation(outcomes):
    conv = OpenAICompatConversation("sys", TOOL_SPECS, model="m", base_url="http://test", api_key="k")
    stub = _StubCompletions(outcomes)
    conv._client = type("C", (), {"chat": type("Ch", (), {"completions": stub})()})()
    conv.add_user_message("fix it")
    return conv, stub


def test_retries_when_provider_rejects_tool_json():
    conv, stub = _conversation([_tool_use_failed(), _completion('{"command": "pytest -q"}')])
    turn = conv.next_turn()
    assert turn.tool_calls[0].arguments == {"command": "pytest -q"}
    assert conv.tool_json_retries == 1
    assert stub.calls[1]["temperature"] >= 0.7
    # The retry points at where the JSON broke, then the good turn follows.
    roles = [m["role"] for m in conv._messages]
    assert roles == ["system", "user", "user", "assistant"]
    feedback = conv._messages[2]["content"]
    assert "not valid JSON" in feedback and '"pytest -q"⟪HERE⟫]' in feedback


# What Groq returned on the benchmark's undo-redo-history task: a long heredoc
# command whose string was closed with "] instead of "}.
HEREDOC = (
    '{"name": "run_command", "arguments": {"command":"python - <<\'PY\'\\n'
    + "print(\'after undo:\', doc.text)\\n" * 40
    + 'PY"], "timeout_seconds": 100000}"}'
)


def test_feedback_shows_only_the_broken_spot():
    conv, _ = _conversation([_tool_use_failed(HEREDOC), _completion('{"command": "pytest -q"}')])
    conv.next_turn()
    feedback = conv._messages[2]["content"]
    assert 'PY"⟪HERE⟫], "timeout' in feedback
    assert "at character" in feedback and "write_file" in feedback
    assert len(feedback) < len(HEREDOC) / 2  # not the whole broken output again


def test_repeated_rejections_replace_the_note():
    conv, _ = _conversation([_tool_use_failed(HEREDOC)] * 3 + [_completion('{"command": "pytest -q"}')])
    conv.next_turn()
    assert conv.tool_json_retries == 3
    roles = [m["role"] for m in conv._messages]
    assert roles == ["system", "user", "user", "assistant"]


def test_gives_up_after_max_retries():
    conv, _ = _conversation([_tool_use_failed()] * (MAX_TOOL_JSON_RETRIES + 1))
    with pytest.raises(BadRequestError):
        conv.next_turn()


def test_client_side_bad_json_becomes_parse_error():
    conv, _ = _conversation([_completion('{"command": "pytest -q"')])
    turn = conv.next_turn()
    assert turn.tool_calls[0].parse_error
    assert turn.stop_reason == "tool_use"


def test_recovers_from_unparseable_reply():
    body = {"message": "Parsing failed.", "code": "output_parse_failed",
            "failed_generation": "We need to call finish with success true and summary."}
    response = httpx.Response(400, json={"error": body}, request=httpx.Request("POST", "http://test/chat/completions"))
    err = BadRequestError("Error code: 400", response=response, body=body)
    conv, _ = _conversation([err, _completion('{"command": "pytest -q"}')])
    assert conv.next_turn().tool_calls[0].name == "run_command"
    feedback = conv._messages[2]["content"]
    assert "could not be parsed" in feedback and "real tool call" in feedback
    assert "We need to call finish" in feedback


def test_other_bad_requests_are_not_retried():
    body = {"message": "model not found", "code": "model_not_found"}
    response = httpx.Response(400, json={"error": body}, request=httpx.Request("POST", "http://test/chat/completions"))
    conv, stub = _conversation([BadRequestError("Error code: 400", response=response, body=body)])
    with pytest.raises(BadRequestError):
        conv.next_turn()
    assert len(stub.calls) == 1
