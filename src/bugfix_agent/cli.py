"""Command line entry point: `bugfix-agent fix --repo ... --issue-file ...`."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from dotenv import load_dotenv
from rich.console import Console
from rich.panel import Panel
from rich.syntax import Syntax
from rich.table import Table

from .llm import ConfigError, build_conversation_factory
from .runner import run_task
from .sandbox import SandboxError


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="bugfix-agent", description="An AI agent that fixes bugs in Python repos.")
    sub = p.add_subparsers(dest="command", required=True)

    fix = sub.add_parser("fix", help="Fix one issue in a repository.")
    fix.add_argument("--repo", type=Path, required=True, help="Path to the repository.")
    issue = fix.add_mutually_exclusive_group(required=True)
    issue.add_argument("--issue", help="Issue text.")
    issue.add_argument("--issue-file", type=Path, help="File containing the issue text.")
    fix.add_argument("--test-cmd", default="python -m pytest -q", help="Command that runs the tests.")
    fix.add_argument(
        "--setup-cmd",
        default=None,
        help="Command run once with network access before the agent starts "
        "(default: pip install -r requirements.txt if that file exists).",
    )
    fix.add_argument("--sandbox", choices=["docker", "local"], default="docker",
                     help="'local' runs commands on your machine without isolation; for debugging only.")
    fix.add_argument("--provider", help="Overrides LLM_PROVIDER.")
    fix.add_argument("--model", help="Overrides LLM_MODEL.")
    fix.add_argument("--max-steps", type=int, default=40)
    fix.add_argument("--runs-dir", type=Path, default=Path("runs"))
    return p


def main(argv: list[str] | None = None) -> int:
    load_dotenv()
    args = _parser().parse_args(argv)
    console = Console()

    try:
        factory, model_label = build_conversation_factory(args.provider, args.model)
    except ConfigError as e:
        console.print(f"[red]Config error:[/red] {e}")
        return 2

    repo: Path = args.repo
    if not repo.is_dir():
        console.print(f"[red]Not a directory:[/red] {repo}")
        return 2
    issue_text = args.issue_file.read_text() if args.issue_file else args.issue
    setup_cmd = args.setup_cmd
    if setup_cmd is None and (repo / "requirements.txt").exists():
        setup_cmd = "pip install -r requirements.txt"

    if args.sandbox == "local":
        console.print("[yellow]Warning: local sandbox runs model-written commands on your machine.[/yellow]")
    console.print(Panel.fit(
        f"[bold]Repo:[/bold] {repo}\n[bold]Model:[/bold] {model_label}\n[bold]Sandbox:[/bold] {args.sandbox}",
        title="bugfix-agent",
    ))

    try:
        report = run_task(
            repo=repo,
            issue=issue_text,
            factory=factory,
            model_label=model_label,
            test_cmd=args.test_cmd,
            setup_cmd=setup_cmd,
            sandbox_kind=args.sandbox,
            max_steps=args.max_steps,
            runs_dir=args.runs_dir,
            console=console,
        )
    except SandboxError as e:
        console.print(f"[red]Sandbox error:[/red] {e}")
        return 1

    a = report.agent
    if report.patch:
        console.print(Panel(Syntax(report.patch, "diff", word_wrap=True), title="Patch"))
    else:
        console.print("[yellow]The agent made no changes.[/yellow]")

    table = Table(show_header=False, box=None)
    table.add_row("Agent status", a.status)
    table.add_row("Agent says fixed", "yes" if a.claimed_success else "no")
    verdict = {True: "[green]PASS[/green]", False: "[red]FAIL[/red]", None: "not run"}[report.tests_passed]
    table.add_row("Tests (checked by harness)", verdict)
    table.add_row("Steps", str(a.steps))
    table.add_row("Tokens in / out", f"{a.input_tokens:,} / {a.output_tokens:,}")
    table.add_row("Time", f"{a.duration_s}s")
    table.add_row("Saved to", report.run_dir)
    console.print(Panel(table, title="Result"))
    if a.summary:
        console.print(Panel(a.summary, title="Agent summary"))

    return 0 if report.tests_passed else 1


if __name__ == "__main__":
    sys.exit(main())
