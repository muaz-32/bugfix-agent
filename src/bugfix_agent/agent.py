"""The agent loop: model picks tools, harness runs them, repeat until `finish`."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from typing import Any

from rich.console import Console
from rich.markup import escape

from .features import Features
from .llm import ConversationFactory, ToolCall, ToolResult
from .prompts import (
    NUDGE_NO_TOOL_CALL,
    REVIEW_BEFORE_FINISH,
    SYSTEM_PROMPT,
    build_task_prompt,
    gate_rejection,
)
from .sandbox import Sandbox
from .tools import OUTLINE_SPEC, TOOL_SPECS, ToolExecutor, truncate

MAX_IDLE_TURNS = 3  # turns in a row without a tool call before giving up
TEXT_FINISH_ID = "text-finish"
MAX_GATE_REJECTIONS = 2  # after this many, accept `finish` even if tests still fail
TRIM_KEEP_LAST = 4  # with the `trim` feature, the most recent tool outputs stay in full


def finish_from_text(text: str) -> dict[str, Any] | None:
    """The arguments of a `finish` call the model wrote as plain text instead of calling the tool.

    gpt-oss often ends with a reply that is only `{"success": true, "summary": "..."}`.
    Accept it when the whole reply is such an object (a ```json fence is allowed):
    `success` a boolean, `summary` a string, and no other keys.
    """
    body = text.strip()
    if body.startswith("```"):
        body = body.strip("`").strip()
        if body.startswith("json"):
            body = body[4:]
    try:
        args = json.loads(body)
    except (json.JSONDecodeError, ValueError):
        return None
    if (isinstance(args, dict) and set(args) == {"success", "summary"}
            and isinstance(args["success"], bool) and isinstance(args["summary"], str)):
        return args
    return None


@dataclass
class AgentResult:
    status: str  # finished | max_steps | refused | no_tool_calls | context_limit | llm_error
    claimed_success: bool
    summary: str
    steps: int
    input_tokens: int
    output_tokens: int
    duration_s: float
    trajectory: list[dict[str, Any]] = field(default_factory=list)
    # How often each harness intervention happened (reviews, gate rejections, ...).
    interventions: dict[str, int] = field(default_factory=dict)


CONTEXT_LIMIT_PHRASES = (
    "request too large",          # Groq: request bigger than the per-minute token limit
    "context_length_exceeded",    # OpenAI-compatible APIs
    "maximum context length",
    "prompt is too long",         # Anthropic
)


def is_context_limit(e: Exception) -> bool:
    """True if a provider error means the request (the conversation so far) is too big."""
    if getattr(e, "status_code", None) == 413:
        return True
    text = str(e).lower()
    return any(phrase in text for phrase in CONTEXT_LIMIT_PHRASES)


class BugFixAgent:
    def __init__(
        self,
        new_conversation: ConversationFactory,
        sandbox: Sandbox,
        *,
        max_steps: int = 40,
        command_timeout: int = 120,
        max_output_chars: int = 12_000,
        console: Console | None = None,
        features: Features = Features(),
    ) -> None:
        self.new_conversation = new_conversation
        self.sandbox = sandbox
        self.max_steps = max_steps
        self.features = features
        self.executor = ToolExecutor(
            sandbox, command_timeout=command_timeout, max_output_chars=max_output_chars,
            fix_line_numbers=features.edit_hints,
        )
        self.console = console or Console(quiet=True)

    def run(self, issue: str, test_cmd: str | None = None) -> AgentResult:
        started = time.monotonic()
        f = self.features
        tools = TOOL_SPECS + ([OUTLINE_SPEC] if f.outline else [])
        conv = self.new_conversation(SYSTEM_PROMPT, tools)
        tree = self.executor._tool_list_files(".", 2)
        initial_tests = None
        if f.prerun and test_cmd:
            res = self.sandbox.exec(test_cmd, timeout=self.executor.command_timeout)
            initial_tests = truncate(f"[exit code {res.exit_code}]\n{res.output}", 4000)
        conv.add_user_message(build_task_prompt(issue, test_cmd, tree, initial_tests))
        interventions = {"reviews": 0, "gate_rejections": 0, "text_finishes": 0}

        trajectory: list[dict[str, Any]] = []
        status, summary, claimed = "max_steps", "", False
        tokens_in = tokens_out = idle = 0
        step = 0

        for step in range(1, self.max_steps + 1):
            try:
                turn = conv.next_turn()
            except Exception as e:  # provider error that survived the SDK's retries
                detail = getattr(e, "body", None)  # SDK API errors carry the provider's message here
                summary = f"{type(e).__name__}: {e}" + (f"\n{detail}" if detail else "")
                # The conversation outgrew what the model accepts in one request. Unlike a rate
                # limit this won't pass on a retry: the agent ran out of room, so it's a failure.
                status = "context_limit" if is_context_limit(e) else "llm_error"
                self.console.print(f"[red]LLM error:[/red] {escape(summary)}")
                break

            tokens_in += turn.input_tokens
            tokens_out += turn.output_tokens
            record: dict[str, Any] = {
                "step": step,
                "text": turn.text,
                "stop_reason": turn.stop_reason,
                "tool_calls": [{"id": c.id, "name": c.name, "arguments": c.arguments} for c in turn.tool_calls],
                "results": [],
            }
            self._show_turn(step, turn.text, turn.tool_calls)

            if turn.stop_reason == "refusal":
                status, summary = "refused", "The model declined the request."
                trajectory.append(record)
                break

            text_args = None if turn.tool_calls else finish_from_text(turn.text)
            if text_args is not None:
                # A finish written as text: handled like the real call, review and gate included.
                interventions["text_finishes"] += 1
                idle = 0
                record["text_finish"] = True
                pushback = self._finish_pushback(
                    ToolCall(id=TEXT_FINISH_ID, name="finish", arguments=text_args), test_cmd, interventions)
                trajectory.append(record)
                if pushback:
                    record["pushback"] = pushback.splitlines()[0]
                    self.console.print(f"  [yellow]↺ {escape(pushback.splitlines()[0][:140])}[/]")
                    conv.add_user_message(pushback)
                    continue
                status, summary, claimed = "finished", text_args["summary"], text_args["success"]
                break

            if not turn.tool_calls:
                trajectory.append(record)
                idle += 1
                if idle >= MAX_IDLE_TURNS:
                    status, summary = "no_tool_calls", turn.text
                    break
                conv.add_user_message(NUDGE_NO_TOOL_CALL)
                continue
            idle = 0

            results: list[ToolResult] = []
            finish_call: ToolCall | None = None
            for call in turn.tool_calls:
                if call.name == "finish" and not call.parse_error:
                    finish_call = call
                    results.append(ToolResult(call.id, call.name, "Task finished."))
                else:
                    result = self.executor.execute(call)
                    self._show_result(result)
                    results.append(result)

            if finish_call is not None:
                # Runs after the turn's other calls, so their edits are already applied.
                pushback = self._finish_pushback(finish_call, test_cmd, interventions)
                if pushback:
                    i = next(i for i, r in enumerate(results) if r.call_id == finish_call.id)
                    results[i] = ToolResult(finish_call.id, "finish", pushback)
                    record["pushback"] = pushback.splitlines()[0]
                    self.console.print(f"  [yellow]↺ {escape(pushback.splitlines()[0][:140])}[/]")
                    finish_call = None

            remaining = self.max_steps - step
            if finish_call is None and remaining in (5, 1):
                results[-1].content += (
                    f"\n\n[harness] {remaining} step(s) left. Wrap up and call `finish` soon."
                )

            conv.add_tool_results(results)
            if f.trim:
                conv.compact(keep_last=TRIM_KEEP_LAST)
            record["results"] = [
                {"name": r.name, "is_error": r.is_error, "content": r.content} for r in results
            ]
            trajectory.append(record)

            if finish_call is not None:
                status = "finished"
                summary = str(finish_call.arguments.get("summary", ""))
                claimed = bool(finish_call.arguments.get("success", True))
                break

        # Tool calls the provider rejected as malformed and the backend retried.
        interventions["tool_json_retries"] = getattr(conv, "tool_json_retries", 0)
        # Tool calls broken only by a stray bracket or quote, repaired and run.
        interventions["tool_json_repairs"] = getattr(conv, "tool_json_repairs", 0)
        return AgentResult(
            status=status,
            claimed_success=claimed,
            summary=summary,
            steps=step,
            input_tokens=tokens_in,
            output_tokens=tokens_out,
            duration_s=round(time.monotonic() - started, 1),
            trajectory=trajectory,
            interventions={k: v for k, v in interventions.items() if v},
        )

    def _finish_pushback(self, call: ToolCall, test_cmd: str | None, counts: dict[str, int]) -> str | None:
        """With `review`/`gate` enabled, a reason to keep working instead of finishing."""
        if not call.arguments.get("success", True):
            return None  # giving up is always allowed
        if self.features.review and counts["reviews"] == 0:
            counts["reviews"] += 1
            return REVIEW_BEFORE_FINISH
        if self.features.gate and test_cmd and counts["gate_rejections"] < MAX_GATE_REJECTIONS:
            res = self.sandbox.exec(test_cmd, timeout=600)
            if res.exit_code != 0:
                counts["gate_rejections"] += 1
                return gate_rejection(test_cmd, truncate(res.output, 3000))
        return None

    # -- console output -----------------------------------------------------
    def _show_turn(self, step: int, text: str, calls: list[ToolCall]) -> None:
        self.console.rule(f"[bold]Step {step}", style="grey50")
        if text.strip():
            self.console.print(f"[italic grey70]{escape(text.strip())}[/]")
        for c in calls:
            args = json.dumps(c.arguments, ensure_ascii=False)
            if len(args) > 200:
                args = args[:200] + "…"
            self.console.print(f"[cyan]→ {c.name}[/cyan] {escape(args)}")

    def _show_result(self, r: ToolResult) -> None:
        first = r.content.strip().splitlines()[0] if r.content.strip() else ""
        color = "red" if r.is_error else "green"
        self.console.print(f"  [{color}]{'✗' if r.is_error else '✓'}[/] {escape(first[:160])}")
