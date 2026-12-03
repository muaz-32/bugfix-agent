"""GitHub integration: read an issue, clone the repo, and open a pull request.

Uses the GitHub CLI (`gh`) so authentication is whatever `gh auth login` set up;
this code never sees a token.
"""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

from .runner import RunReport


class GitHubError(Exception):
    pass


@dataclass
class Issue:
    repo: str  # "owner/name"
    number: int
    title: str
    body: str
    url: str
    state: str

    def as_task_text(self) -> str:
        return f"{self.title}\n\n{self.body or '(no description)'}"


_URL = re.compile(r"^https?://github\.com/([\w.-]+/[\w.-]+)/issues/(\d+)/?(?:[#?].*)?$")
_SHORT = re.compile(r"^([\w.-]+/[\w.-]+)#(\d+)$")


def parse_issue_ref(ref: str, repo: str | None = None) -> tuple[str, int]:
    """Accepts an issue URL, "owner/repo#12", or "12" together with repo="owner/repo"."""
    ref = ref.strip()
    if m := _URL.match(ref) or _SHORT.match(ref):
        return m.group(1), int(m.group(2))
    if ref.lstrip("#").isdigit():
        if not repo:
            raise GitHubError("Give the repository too, e.g. --repo owner/name, or pass the issue URL.")
        return repo, int(ref.lstrip("#"))
    raise GitHubError(f"Not an issue reference: {ref!r}. Use a URL, owner/repo#N, or N with --repo.")


def _run(cmd: list[str], *, cwd: Path | None = None, input: str | None = None) -> str:
    try:
        r = subprocess.run(cmd, cwd=cwd, input=input, capture_output=True, text=True, timeout=300)
    except FileNotFoundError as e:
        raise GitHubError(f"{cmd[0]} is not installed or not on PATH.") from e
    if r.returncode != 0:
        raise GitHubError(f"`{' '.join(cmd[:3])} …` failed: {(r.stderr or r.stdout).strip()}")
    return r.stdout


def gh(*args: str, cwd: Path | None = None, input: str | None = None) -> str:
    return _run(["gh", *args], cwd=cwd, input=input)


def git(*args: str, cwd: Path, input: str | None = None) -> str:
    return _run(["git", *args], cwd=cwd, input=input)


def check_auth() -> None:
    try:
        gh("auth", "status")
    except GitHubError as e:
        raise GitHubError("The GitHub CLI isn't logged in. Run `gh auth login` first.") from e


def fetch_issue(repo: str, number: int) -> Issue:
    import json

    data = json.loads(gh("issue", "view", str(number), "--repo", repo, "--json", "number,title,body,url,state"))
    return Issue(repo, data["number"], data["title"], data.get("body") or "", data["url"], data["state"])


def viewer_can_push(repo: str) -> bool:
    perm = gh("repo", "view", repo, "--json", "viewerPermission", "--jq", ".viewerPermission").strip()
    return perm in {"ADMIN", "MAINTAIN", "WRITE"}


def clone(repo: str, dest: Path) -> str:
    """Clone `repo` into `dest` and return the default branch name."""
    gh("repo", "clone", repo, str(dest), "--", "--quiet")
    return git("rev-parse", "--abbrev-ref", "HEAD", cwd=dest).strip()


def bot_identity() -> tuple[str, str]:
    """Commit as bugfix-agent, attributed to the logged-in user via their private noreply email."""
    import json

    user = json.loads(gh("api", "user"))
    return "bugfix-agent", f"{user['id']}+{user['login']}@users.noreply.github.com"


def branch_name(issue: Issue, existing: set[str]) -> str:
    base = f"bugfix-agent/issue-{issue.number}"
    name, n = base, 2
    while name in existing:
        name, n = f"{base}-{n}", n + 1
    return name


def remote_branches(clone_dir: Path) -> set[str]:
    out = git("ls-remote", "--heads", "origin", cwd=clone_dir)
    return {line.split("refs/heads/", 1)[1] for line in out.splitlines() if "refs/heads/" in line}


def commit_patch(clone_dir: Path, branch: str, patch: str, message: str, author: tuple[str, str]) -> str:
    """Create `branch`, apply the agent's patch, commit it, and return the commit sha."""
    git("checkout", "-q", "-b", branch, cwd=clone_dir)
    git("apply", "--whitespace=nowarn", "-", cwd=clone_dir, input=patch)
    git("add", "-A", cwd=clone_dir)
    name, email = author
    git("-c", f"user.name={name}", "-c", f"user.email={email}", "commit", "-q", "-F", "-",
        cwd=clone_dir, input=message)
    return git("rev-parse", "HEAD", cwd=clone_dir).strip()


def push_and_open_pr(clone_dir: Path, issue: Issue, branch: str, base: str, title: str, body: str,
                     *, draft: bool = False) -> str:
    """Push the branch (never the base branch) and open a PR. Returns the PR URL."""
    if branch == base:
        raise GitHubError("Refusing to push to the default branch.")
    git("push", "-q", "-u", "origin", branch, cwd=clone_dir)
    args = ["pr", "create", "--repo", issue.repo, "--base", base, "--head", branch,
            "--title", title, "--body-file", "-"]
    if draft:
        args.append("--draft")
    return gh(*args, cwd=clone_dir, input=body).strip().splitlines()[-1]


def pr_title(issue: Issue) -> str:
    return f"Fix #{issue.number}: {issue.title}"


def commit_message(issue: Issue, report: RunReport) -> str:
    summary = report.agent.summary.strip() or "Automated fix."
    return f"{pr_title(issue)}\n\n{summary}\n\nFixes #{issue.number}\n"


def describe_call(name: str, args: dict) -> str:
    """A short, readable summary of one tool call for the PR description."""
    def code(text: object, limit: int = 70) -> str:
        s = " ".join(str(text).split()).replace("`", "'")
        return f"`{s[:limit]}{'…' if len(s) > limit else ''}`" if s else ""

    path = args.get("path") or ""
    if name == "run_command":
        return code(args.get("command", ""))
    if name == "search_code":
        where = f" in {code(path)}" if path not in ("", ".") else ""
        return f"for {code(args.get('pattern', ''))}{where}"
    if name == "read_file":
        start, end = args.get("start_line"), args.get("end_line")
        lines = f" (lines {start or 1}–{end})" if end else ""
        return f"{code(path)}{lines}"
    if name in ("edit_file", "write_file", "list_files"):
        return code(path or ".")
    return ""


def render_pr_body(issue: Issue, report: RunReport, test_cmd: str | None) -> str:
    a = report.agent
    verdict = {True: "✅ **PASS**", False: "❌ **FAIL**", None: "not run"}[report.tests_passed]
    steps = []
    for rec in a.trajectory:
        for call, res in zip(rec["tool_calls"], rec["results"] or [{}] * len(rec["tool_calls"])):
            if call["name"] == "finish":
                continue
            mark = " ⚠️ _(error, agent retried)_" if res.get("is_error") else ""
            steps.append(f"- `{call['name']}` {describe_call(call['name'], call['arguments'])}{mark}")

    return f"""\
Fixes #{issue.number}

## Root cause and fix
{a.summary.strip() or "_The agent did not give a summary._"}

## Verification
After the agent finished, the harness re-ran the test suite itself \
(`{test_cmd or "none"}`) instead of trusting the agent's claim: {verdict}

| Model | Steps | Tokens in / out | Time |
|---|---|---|---|
| `{report.model}` | {a.steps} | {a.input_tokens:,} / {a.output_tokens:,} | {a.duration_s}s |

<details><summary>What the agent did</summary>

{chr(10).join(steps) or "_no tool calls_"}

</details>

---
🤖 Opened by bugfix-agent after a human approved the patch. Please review before merging.
"""
