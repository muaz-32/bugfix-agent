"""The agent loop: model picks tools, harness runs them, repeat until `finish`."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from typing import Any

from rich.console import Console
from rich.markup import escape

from .llm import ConversationFactory, ToolCall, ToolResult
from .prompts import NUDGE_NO_TOOL_CALL, SYSTEM_PROMPT, build_task_prompt
from .sandbox import Sandbox
from .tools import TOOL_SPECS, ToolExecutor

MAX_IDLE_TURNS = 3  # turns in a row without a tool call before giving up


@dataclass
class AgentResult:
    status: str  # finished | max_steps | refused | no_tool_calls | llm_error
    claimed_success: bool
    summary: str
    steps: int
    input_tokens: int
    output_tokens: int
    duration_s: float
    trajectory: list[dict[str, Any]] = field(default_factory=list)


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
    ) -> None:
        self.new_conversation = new_conversation
        self.sandbox = sandbox
        self.max_steps = max_steps
        self.executor = ToolExecutor(sandbox, command_timeout=command_timeout, max_output_chars=max_output_chars)
        self.console = console or Console(quiet=True)

    def run(self, issue: str, test_cmd: str | None = None) -> AgentResult:
        started = time.monotonic()
        conv = self.new_conversation(SYSTEM_PROMPT, TOOL_SPECS)
        tree = self.executor._tool_list_files(".", 2)
        conv.add_user_message(build_task_prompt(issue, test_cmd, tree))

        trajectory: list[dict[str, Any]] = []
        status, summary, claimed = "max_steps", "", False
        tokens_in = tokens_out = idle = 0
        step = 0

        for step in range(1, self.max_steps + 1):
            try:
                turn = conv.next_turn()
            except Exception as e:  # provider error that survived the SDK's retries
                detail = getattr(e, "body", None)  # SDK API errors carry the provider's message here
                status, summary = "llm_error", f"{type(e).__name__}: {e}" + (f"\n{detail}" if detail else "")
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

            remaining = self.max_steps - step
            if finish_call is None and remaining in (5, 1):
                results[-1].content += (
                    f"\n\n[harness] {remaining} step(s) left. Wrap up and call `finish` soon."
                )

            conv.add_tool_results(results)
            record["results"] = [
                {"name": r.name, "is_error": r.is_error, "content": r.content} for r in results
            ]
            trajectory.append(record)

            if finish_call is not None:
                status = "finished"
                summary = str(finish_call.arguments.get("summary", ""))
                claimed = bool(finish_call.arguments.get("success", True))
                break

        return AgentResult(
            status=status,
            claimed_success=claimed,
            summary=summary,
            steps=step,
            input_tokens=tokens_in,
            output_tokens=tokens_out,
            duration_s=round(time.monotonic() - started, 1),
            trajectory=trajectory,
        )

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
