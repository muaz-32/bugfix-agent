"""Command line entry point.

    bugfix-agent fix    --repo PATH --issue-file ISSUE.md     # local repo
    bugfix-agent github https://github.com/owner/repo/issues/12  # issue → pull request
"""

from __future__ import annotations

import argparse
import sys
import uuid
from pathlib import Path

from dotenv import load_dotenv
from rich.console import Console
from rich.markup import escape
from rich.panel import Panel
from rich.prompt import Confirm
from rich.syntax import Syntax
from rich.table import Table

from .features import DESCRIPTIONS, Features
from .llm import ConfigError, build_conversation_factory
from .runner import RunReport, run_task
from .sandbox import SandboxError


def detect_setup_cmd(repo: Path) -> str | None:
    """Install the project's dependencies (runs once, with network, before the agent starts)."""
    if (repo / "requirements.txt").exists():
        return "pip install -q -r requirements.txt"
    if (repo / "pyproject.toml").exists() or (repo / "setup.py").exists():
        return "pip install -q -e . || pip install -q ."
    return None


def _add_run_options(p: argparse.ArgumentParser) -> None:
    p.add_argument("--test-cmd", default="python -m pytest -q", help="Command that runs the tests.")
    p.add_argument("--setup-cmd", default=None,
                   help="Command run once with network access before the agent starts "
                        "(default: install requirements.txt / pyproject.toml if present).")
    p.add_argument("--sandbox", choices=["docker", "local"], default="docker",
                   help="'local' runs commands on your machine without isolation; for debugging only.")
    p.add_argument("--provider", help="Overrides LLM_PROVIDER.")
    p.add_argument("--model", help="Overrides LLM_MODEL.")
    p.add_argument("--max-steps", type=int, default=40)
    p.add_argument("--runs-dir", type=Path, default=Path("runs"))
    _add_features_option(p)


def _add_features_option(p: argparse.ArgumentParser) -> None:
    help_lines = "; ".join(f"{name}: {text}" for name, text in DESCRIPTIONS.items())
    p.add_argument("--features", default="", metavar="LIST",
                   help=f"Comma-separated agent improvements, or 'all' (default: none, the baseline). {help_lines}")


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="bugfix-agent", description="An AI agent that fixes bugs in Python repos.")
    sub = p.add_subparsers(dest="command", required=True)

    fix = sub.add_parser("fix", help="Fix one issue in a local repository.")
    fix.add_argument("--repo", type=Path, required=True, help="Path to the repository.")
    issue = fix.add_mutually_exclusive_group(required=True)
    issue.add_argument("--issue", help="Issue text.")
    issue.add_argument("--issue-file", type=Path, help="File containing the issue text.")
    _add_run_options(fix)

    ghp = sub.add_parser("github", help="Fix a GitHub issue and (after your approval) open a pull request.")
    ghp.add_argument("issue", help="Issue URL, owner/repo#N, or N together with --repo.")
    ghp.add_argument("--repo", help="owner/name, when the issue is given as a number.")
    approval = ghp.add_mutually_exclusive_group()
    approval.add_argument("--yes", action="store_true", help="Open the PR without asking (tests must pass).")
    approval.add_argument("--no-pr", action="store_true", help="Never open a PR; just produce the patch.")
    _add_run_options(ghp)

    bench = sub.add_parser("bench", help="Benchmark the agent on bugs with hidden tests.")
    bsub = bench.add_subparsers(dest="bench_command", required=True)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--tasks", type=Path, default=Path("bench/tasks"), help="Folder of benchmark tasks.")
    common.add_argument("--only", help="Comma-separated task ids to include.")
    common.add_argument("--results-dir", type=Path, default=Path("bench/results"))

    brun = bsub.add_parser("run", parents=[common], help="Run the agent on the tasks (resumes if interrupted).")
    brun.add_argument("--provider", help="Overrides LLM_PROVIDER.")
    brun.add_argument("--model", help="Overrides LLM_MODEL.")
    brun.add_argument("--max-steps", type=int, default=30)
    brun.add_argument("--sandbox", choices=["docker", "local"], default="docker")
    brun.add_argument("--rerun", action="store_true", help="Run tasks again even if they already have results.")
    brun.add_argument("--verbose", action="store_true", help="Show every agent step.")
    brun.add_argument("--runs-dir", type=Path, default=Path("runs/bench"))
    _add_features_option(brun)

    bsub.add_parser("validate", parents=[common], help="Check each task: buggy code fails, reference fix passes.")
    brep = bsub.add_parser("report", parents=[common], help="Write the results table.")
    brep.add_argument("--out", type=Path, default=Path("bench/RESULTS.md"))
    return p


def _show_report(console: Console, report: RunReport) -> None:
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


def _run(console: Console, args, repo: Path, issue_text: str) -> RunReport | None:
    try:
        factory, model_label = build_conversation_factory(args.provider, args.model)
        features = Features.parse(args.features)
    except (ConfigError, ValueError) as e:
        console.print(f"[red]Config error:[/red] {e}")
        return None

    setup_cmd = args.setup_cmd if args.setup_cmd is not None else detect_setup_cmd(repo)
    if args.sandbox == "local":
        console.print("[yellow]Warning: local sandbox runs model-written commands on your machine.[/yellow]")
    console.print(Panel.fit(
        f"[bold]Repo:[/bold] {repo}\n[bold]Model:[/bold] {model_label}\n[bold]Sandbox:[/bold] {args.sandbox}"
        f"\n[bold]Features:[/bold] {features.label}",
        title="bugfix-agent",
    ))
    try:
        report = run_task(
            repo=repo, issue=issue_text, factory=factory, model_label=model_label,
            test_cmd=args.test_cmd, setup_cmd=setup_cmd, sandbox_kind=args.sandbox,
            max_steps=args.max_steps, runs_dir=args.runs_dir, console=console, features=features,
        )
    except SandboxError as e:
        console.print(f"[red]Sandbox error:[/red] {e}")
        return None
    _show_report(console, report)
    return report


def cmd_fix(console: Console, args) -> int:
    if not args.repo.is_dir():
        console.print(f"[red]Not a directory:[/red] {args.repo}")
        return 2
    issue_text = args.issue_file.read_text() if args.issue_file else args.issue
    report = _run(console, args, args.repo, issue_text)
    return 0 if report and report.tests_passed else 1


def cmd_github(console: Console, args) -> int:
    from . import github as gh

    try:
        repo_name, number = gh.parse_issue_ref(args.issue, args.repo)
        gh.check_auth()
        issue = gh.fetch_issue(repo_name, number)
    except gh.GitHubError as e:
        console.print(f"[red]GitHub error:[/red] {e}")
        return 2
    console.print(Panel(f"[bold]{escape(issue.title)}[/bold]\n{issue.url}", title=f"Issue #{issue.number}"))
    if issue.state != "OPEN":
        console.print(f"[yellow]Note: this issue is {issue.state.lower()}.[/yellow]")

    clone_dir = (args.runs_dir.resolve() / "clones"
                 / f"{repo_name.replace('/', '-')}-issue-{issue.number}-{uuid.uuid4().hex[:6]}")
    clone_dir.parent.mkdir(parents=True, exist_ok=True)
    try:
        base = gh.clone(repo_name, clone_dir)
    except gh.GitHubError as e:
        console.print(f"[red]Could not clone {repo_name}:[/red] {e}")
        return 1

    report = _run(console, args, clone_dir, issue.as_task_text())
    if report is None:
        return 1

    pr_body = gh.render_pr_body(issue, report, args.test_cmd)
    Path(report.run_dir, "pr_body.md").write_text(pr_body)

    if not report.patch:
        return 1
    if report.tests_passed is not True:
        console.print("[yellow]Not opening a pull request: the harness's test run did not pass.[/yellow]")
        return 1
    if args.no_pr:
        console.print(f"PR description saved to {report.run_dir}/pr_body.md (--no-pr given).")
        return 0

    try:
        if not gh.viewer_can_push(repo_name):
            console.print(f"[yellow]You don't have push access to {repo_name}; not opening a PR. "
                          f"The patch is in {report.run_dir}/patch.diff.[/yellow]")
            return 0
        branch = gh.branch_name(issue, gh.remote_branches(clone_dir))
    except gh.GitHubError as e:
        console.print(f"[red]GitHub error:[/red] {e}")
        return 1

    console.print(f"\nReady to push branch [bold]{branch}[/bold] to {repo_name} and open a pull request "
                  f"into [bold]{base}[/bold].")
    if not args.yes:
        if not sys.stdin.isatty():
            console.print("[yellow]Not a terminal, so I can't ask for approval. Re-run with --yes to open the PR.[/yellow]")
            return 0
        if not Confirm.ask("Open the pull request?", default=False, console=console):
            console.print(f"Skipped. The patch is in {report.run_dir}/patch.diff.")
            return 0

    try:
        gh.commit_patch(clone_dir, branch, report.patch, gh.commit_message(issue, report), gh.bot_identity())
        url = gh.push_and_open_pr(clone_dir, issue, branch, base, gh.pr_title(issue), pr_body)
    except gh.GitHubError as e:
        console.print(f"[red]Could not open the pull request:[/red] {e}")
        return 1
    console.print(Panel(f"[bold green]Pull request opened:[/bold green] {url}", title="Done"))
    return 0


def cmd_bench(console: Console, args) -> int:
    from . import bench

    try:
        tasks = bench.load_tasks(args.tasks, args.only.split(",") if args.only else None)
    except ValueError as e:
        console.print(f"[red]{e}[/red]")
        return 2
    if not tasks:
        console.print(f"[red]No tasks found in {args.tasks}[/red]")
        return 2

    if args.bench_command == "validate":
        bad = 0
        for t in tasks:
            v = bench.validate_task(t)
            if v.ok:
                console.print(f"[green]✓[/green] {t.id} [grey50]({t.difficulty})[/]")
            else:
                bad += 1
                console.print(f"[red]✗ {t.id}[/red]")
                for p in v.problems:
                    console.print(f"    {escape(p)}")
        console.print(f"\n{len(tasks) - bad}/{len(tasks)} tasks valid.")
        return 1 if bad else 0

    if args.bench_command == "report":
        console.print(bench.write_report(args.results_dir, tasks, args.out))
        console.print(f"[grey50]Written to {args.out}[/]")
        return 0

    try:
        factory, model_label = build_conversation_factory(args.provider, args.model)
        features = Features.parse(args.features)
    except (ConfigError, ValueError) as e:
        console.print(f"[red]Config error:[/red] {e}")
        return 2
    console.print(Panel.fit(
        f"[bold]Tasks:[/bold] {len(tasks)}\n[bold]Model:[/bold] {model_label}\n"
        f"[bold]Features:[/bold] {features.label}\n"
        f"[bold]Sandbox:[/bold] {args.sandbox}   [bold]Max steps:[/bold] {args.max_steps}",
        title="bugfix-agent benchmark",
    ))
    try:
        path = bench.run_bench(
            tasks, factory=factory, model_label=model_label, results_dir=args.results_dir,
            runs_dir=args.runs_dir, sandbox_kind=args.sandbox, max_steps=args.max_steps,
            rerun=args.rerun, console=console, agent_console=console if args.verbose else None,
            features=features,
        )
    except KeyboardInterrupt:
        console.print("\n[yellow]Stopped. Results so far are saved; run the same command to resume.[/yellow]")
        return 130
    s = bench.summarize(bench._load_results(path), [t.id for t in tasks])
    console.print(Panel.fit(
        f"[bold]Resolved:[/bold] {s['resolved']}/{s['attempted']} ({s['rate']:.0%})"
        + (f"   [yellow]{s['errors']} not run (re-run to retry)[/yellow]" if s["errors"] else "")
        + f"\n[bold]Said fixed but wasn't:[/bold] {s['false_success']}"
        + f"\n[bold]Results:[/bold] {path}",
        title="Benchmark done",
    ))
    return 0


def main(argv: list[str] | None = None) -> int:
    load_dotenv(Path.cwd() / ".env")
    args = _parser().parse_args(argv)
    console = Console()
    if args.command == "fix":
        return cmd_fix(console, args)
    if args.command == "bench":
        return cmd_bench(console, args)
    return cmd_github(console, args)


if __name__ == "__main__":
    sys.exit(main())
