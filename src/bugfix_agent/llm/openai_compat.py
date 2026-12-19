"""Backend for any OpenAI-compatible chat API.

Covers the free options: Google Gemini, Groq, OpenRouter, and local Ollama.
"""

from __future__ import annotations

import json

import uuid

from openai import BadRequestError, OpenAI
from openai.types.chat import ChatCompletion

from .base import Conversation, ModelTurn, ToolCall, ToolResult, ToolSpec

MAX_TOOL_JSON_RETRIES = 3


def _error_body(e: BadRequestError) -> dict:
    body = e.body if isinstance(e.body, dict) else {}
    inner = body.get("error", body)
    return inner if isinstance(inner, dict) else body


# Provider errors that mean "the model produced something malformed", not "your
# request is wrong". The model can fix these if we tell it what went wrong.
FEEDBACK = {
    # A tool call whose arguments weren't valid JSON.
    "tool_use_failed": (
        "Your last tool call was rejected because its arguments were not valid JSON",
        "Check the quotes and brackets, then make the tool call again. For a long multi-line "
        "script, save it with write_file and run the file instead of putting it all in one command.",
    ),
    # A reply the provider couldn't parse at all, e.g. a tool call written as plain text.
    "output_parse_failed": (
        "Your last reply could not be parsed",
        "To take an action, make a real tool call instead of describing it in text.",
    ),
}


def _recoverable_code(e: BadRequestError) -> str | None:
    for code in (getattr(e, "code", None), _error_body(e).get("code")):
        if code in FEEDBACK:
            return code
    return None


def _failed_generation(e: BadRequestError) -> str:
    value = _error_body(e).get("failed_generation")
    return value if isinstance(value, str) else ""


def _where_it_broke(bad: str) -> str:
    """Point at the spot where the rejected output stops being valid JSON.

    Echoing the whole broken output back tends to make the model copy it again, so
    show the parser's error and only the text around it.
    """
    if not bad:
        return ""
    try:
        json.loads(bad)
    except json.JSONDecodeError as e:
        start, end = max(0, e.pos - 60), e.pos + 40
        before = ("…" if start else "") + bad[start:e.pos]
        after = bad[e.pos:end] + ("…" if end < len(bad) else "")
        return f" ({e.msg} at character {e.pos}):\n{before}⟪HERE⟫{after}\n"
    return f":\n{bad[:300]}\n"


MAX_REPAIR_DELETIONS = 2


def _strings(value) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [s for k, v in value.items() for s in [k, *_strings(v)]]
    if isinstance(value, list):
        return [s for v in value for s in _strings(v)]
    return []


def repair_tool_call(bad: str, tool_names: set[str]) -> tuple[str, dict] | None:
    """Fix a rejected tool call whose only problem is a stray bracket or quote.

    gpt-oss on Groq sometimes ends a long heredoc command with `"]` instead of `"}`
    and adds a stray `"}` after it, then repeats the mistake on every retry. At each
    spot where the parser expected a `,` but found `]` or `"`, drop that character
    (at most twice), and accept the result only if it is a call to a known tool and
    every string in it (above all the command) appears unchanged in what the model
    wrote. Anything else returns None and the normal retry takes over.
    """
    text = bad
    for _ in range(MAX_REPAIR_DELETIONS + 1):
        try:
            call = json.loads(text)
            break
        except json.JSONDecodeError as e:
            fixable = e.msg.startswith("Expecting ',' delimiter") and text[e.pos:e.pos + 1] in ('"', "]")
            if not fixable or len(bad) - len(text) >= MAX_REPAIR_DELETIONS:
                return None
            text = text[:e.pos] + text[e.pos + 1:]
    else:
        return None
    if text == bad or not isinstance(call, dict) or set(call) != {"name", "arguments"}:
        return None
    name, args = call["name"], call["arguments"]
    if name not in tool_names or not isinstance(args, dict):
        return None
    if any(json.dumps(s, ensure_ascii=False)[1:-1] not in bad for s in _strings(args)):
        return None
    return name, args


def _completion_with(name: str, args: dict, model: str) -> ChatCompletion:
    """A stand-in response holding the repaired tool call, so the turn goes on as normal."""
    return ChatCompletion.model_validate({
        "id": f"repaired-{uuid.uuid4().hex[:12]}", "object": "chat.completion", "created": 0, "model": model,
        "choices": [{"index": 0, "finish_reason": "tool_calls", "message": {
            "role": "assistant", "content": None, "tool_calls": [{
                "id": f"call_repaired_{uuid.uuid4().hex[:12]}", "type": "function",
                "function": {"name": name, "arguments": json.dumps(args, ensure_ascii=False)},
            }],
        }}],
    })


class OpenAICompatConversation(Conversation):
    def __init__(
        self,
        system: str,
        tools: list[ToolSpec],
        *,
        model: str,
        base_url: str,
        api_key: str | None,
        max_tokens: int = 8192,
        temperature: float = 0.2,
    ) -> None:
        self.model = model
        # Free tiers rate-limit hard; the SDK retries 429s with backoff.
        self._client = OpenAI(
            base_url=base_url, api_key=api_key or "not-needed", max_retries=6, timeout=300
        )
        self._max_tokens = max_tokens
        self._temperature = temperature
        self._tools = [
            {
                "type": "function",
                "function": {
                    "name": t.name,
                    "description": t.description,
                    "parameters": t.parameters,
                },
            }
            for t in tools
        ]
        self._messages: list[dict] = [{"role": "system", "content": system}]
        self.tool_json_retries = 0
        self.tool_json_repairs = 0
        self._trimmed: set[str] = set()

    def add_user_message(self, text: str) -> None:
        self._messages.append({"role": "user", "content": text})

    def _create(self):
        """Call the API, retrying when the provider rejects malformed model output.

        Some providers (e.g. Groq) validate the model's output server-side and
        return a 400 (`tool_use_failed`, `output_parse_failed`) instead of passing
        it through. A tool call broken only by a stray bracket or quote is repaired
        here and run. Otherwise, since models tend to repeat the same mistake if
        simply resampled, we tell the model where its output broke and ask it to try again.
        """
        feedback_at: int | None = None
        for attempt in range(MAX_TOOL_JSON_RETRIES + 1):
            try:
                return self._client.chat.completions.create(
                    model=self.model,
                    messages=self._messages,
                    tools=self._tools,
                    tool_choice="auto",
                    max_tokens=self._max_tokens,
                    temperature=self._temperature if attempt == 0 else max(self._temperature, 0.7),
                )
            except BadRequestError as e:
                code = _recoverable_code(e)
                if code == "tool_use_failed":
                    names = {t["function"]["name"] for t in self._tools}
                    repaired = repair_tool_call(_failed_generation(e), names)
                    if repaired:
                        self.tool_json_repairs += 1
                        return _completion_with(*repaired, model=self.model)
                if code is None or attempt == MAX_TOOL_JSON_RETRIES:
                    raise
                self.tool_json_retries += 1
                problem, advice = FEEDBACK[code]
                bad = _failed_generation(e)
                if code == "tool_use_failed":
                    where = _where_it_broke(bad)
                else:  # not JSON at all, e.g. a tool call written as prose: a short excerpt
                    where = f":\n{bad[:300]}\n" if bad else ""
                note = {"role": "user", "content": f"[harness] {problem}" + (where or ".\n") + advice}
                # Repeated failures replace the note instead of stacking more of them.
                if feedback_at is None:
                    feedback_at = len(self._messages)
                    self._messages.append(note)
                else:
                    self._messages[feedback_at] = note

    def next_turn(self) -> ModelTurn:
        resp = self._create()
        choice = resp.choices[0]
        msg = choice.message

        tool_calls: list[ToolCall] = []
        history_calls: list[dict] = []
        for tc in msg.tool_calls or []:
            raw_args = tc.function.arguments or "{}"
            try:
                args = json.loads(raw_args)
                if not isinstance(args, dict):
                    raise ValueError("arguments must be a JSON object")
                err = None
            except (json.JSONDecodeError, ValueError) as e:
                args, err = {}, f"Could not parse tool arguments as JSON: {e}"
            tool_calls.append(ToolCall(id=tc.id, name=tc.function.name, arguments=args, parse_error=err))

            entry = {
                "id": tc.id,
                "type": "function",
                "function": {"name": tc.function.name, "arguments": raw_args},
            }
            # Keep provider extras (e.g. Gemini's thought signatures) so they round-trip.
            entry.update(tc.model_extra or {})
            history_calls.append(entry)

        history_msg: dict = {"role": "assistant", "content": msg.content or ""}
        if history_calls:
            history_msg["tool_calls"] = history_calls
        self._messages.append(history_msg)

        if tool_calls:
            stop = "tool_use"
        elif choice.finish_reason == "length":
            stop = "max_tokens"
        elif choice.finish_reason == "content_filter":
            stop = "refusal"
        else:
            stop = "end"

        usage = resp.usage
        return ModelTurn(
            text=msg.content or "",
            tool_calls=tool_calls,
            stop_reason=stop,
            input_tokens=(usage.prompt_tokens or 0) if usage else 0,
            output_tokens=(usage.completion_tokens or 0) if usage else 0,
        )

    TRIM_OVER_CHARS = 800  # outputs longer than this get shortened once they're old
    TRIM_KEEP_CHARS = 300

    def compact(self, keep_last: int) -> None:
        """Every request re-sends the whole history, so long old outputs (whole files,
        test logs) cost tokens on every later step. Keep their start and a note instead."""
        tool_msgs = [m for m in self._messages if m.get("role") == "tool"]
        old = tool_msgs[:-keep_last] if keep_last else tool_msgs
        for m in old:
            content = m.get("content") or ""
            # Tracked by call id: extra keys in a message would be sent to the provider.
            if len(content) > self.TRIM_OVER_CHARS and m["tool_call_id"] not in self._trimmed:
                m["content"] = (
                    content[: self.TRIM_KEEP_CHARS]
                    + f"\n[... {len(content) - self.TRIM_KEEP_CHARS} more characters trimmed to save space;"
                    " run the tool again if you need them ...]"
                )
                self._trimmed.add(m["tool_call_id"])

    def add_tool_results(self, results: list[ToolResult]) -> None:
        for r in results:
            content = f"ERROR: {r.content}" if r.is_error else r.content
            self._messages.append({"role": "tool", "tool_call_id": r.call_id, "content": content})
