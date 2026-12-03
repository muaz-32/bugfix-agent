"""GitHub flow tests. `gh` calls are faked; git operations run for real on temp repos."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

from bugfix_agent import cli
from bugfix_agent import github as gh
from bugfix_agent.patch import diff_trees

from test_agent import EXAMPLE, FIX_SCRIPT, ScriptedConversation, factory_for

ISSUE = gh.Issue(
    repo="octo/shop", number=7, title="Bulk discount not applied at exactly 10 units",
    body="Ordering 10 notebooks charges full price.", url="https://github.com/octo/shop/issues/7", state="OPEN",
)


def _git(*args, cwd):
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout


def _make_repo(dest: Path) -> None:
    shutil.copytree(EXAMPLE, dest, ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
    _git("init", "-q", "-b", "main", cwd=dest)
    _git("add", "-A", cwd=dest)
    _git("-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-q", "-m", "init", cwd=dest)


@pytest.mark.parametrize("ref, repo, expected", [
    ("https://github.com/octo/shop/issues/7", None, ("octo/shop", 7)),
    ("https://github.com/octo/my.repo-2/issues/12#issuecomment-1", None, ("octo/my.repo-2", 12)),
    ("octo/shop#7", None, ("octo/shop", 7)),
    ("7", "octo/shop", ("octo/shop", 7)),
    ("#7", "octo/shop", ("octo/shop", 7)),
])
def test_parse_issue_ref(ref, repo, expected):
    assert gh.parse_issue_ref(ref, repo) == expected


@pytest.mark.parametrize("ref, repo", [("7", None), ("https://github.com/octo/shop/pull/7", None), ("nope", None)])
def test_parse_issue_ref_rejects_bad_input(ref, repo):
    with pytest.raises(gh.GitHubError):
        gh.parse_issue_ref(ref, repo)


def test_branch_name_avoids_existing_branches():
    assert gh.branch_name(ISSUE, set()) == "bugfix-agent/issue-7"
    taken = {"bugfix-agent/issue-7", "bugfix-agent/issue-7-2"}
    assert gh.branch_name(ISSUE, taken) == "bugfix-agent/issue-7-3"


def test_commit_patch_applies_agent_diff(tmp_path):
    repo = tmp_path / "repo"
    _make_repo(repo)
    edited = tmp_path / "edited"
    shutil.copytree(repo, edited, ignore=shutil.ignore_patterns(".git"))
    cart = edited / "pricing" / "cart.py"
    cart.write_text(cart.read_text().replace("quantity > min_qty", "quantity >= min_qty"))
    (edited / "tests" / "test_boundary.py").write_text("def test_new():\n    assert True\n")

    patch = diff_trees(repo, edited)
    sha = gh.commit_patch(repo, "bugfix-agent/issue-7", patch, "Fix #7: boundary\n\nFixes #7\n",
                          ("bugfix-agent", "1+me@users.noreply.github.com"))

    assert _git("rev-parse", "--abbrev-ref", "HEAD", cwd=repo).strip() == "bugfix-agent/issue-7"
    assert "quantity >= min_qty" in (repo / "pricing" / "cart.py").read_text()
    assert (repo / "tests" / "test_boundary.py").exists()
    log = _git("log", "-1", "--format=%an <%ae>%n%B", sha, cwd=repo)
    assert log.startswith("bugfix-agent <1+me@users.noreply.github.com>")
    assert "Fixes #7" in log
    assert _git("status", "--porcelain", cwd=repo) == ""


def test_never_pushes_to_default_branch(tmp_path):
    with pytest.raises(gh.GitHubError, match="default branch"):
        gh.push_and_open_pr(tmp_path, ISSUE, "main", "main", "t", "b")


class FakeGitHub:
    """Stands in for the network-facing parts of bugfix_agent.github."""

    def __init__(self, monkeypatch, *, can_push=True):
        self.opened: list[dict] = []
        monkeypatch.setattr(gh, "check_auth", lambda: None)
        monkeypatch.setattr(gh, "fetch_issue", lambda repo, n: ISSUE)
        monkeypatch.setattr(gh, "clone", self.clone)
        monkeypatch.setattr(gh, "viewer_can_push", lambda repo: can_push)
        monkeypatch.setattr(gh, "remote_branches", lambda d: {"main"})
        monkeypatch.setattr(gh, "bot_identity", lambda: ("bugfix-agent", "1+me@users.noreply.github.com"))
        monkeypatch.setattr(gh, "push_and_open_pr", self.push_and_open_pr)

    def clone(self, repo, dest):
        _make_repo(dest)
        return "main"

    def push_and_open_pr(self, clone_dir, issue, branch, base, title, body, *, draft=False):
        self.opened.append(dict(clone_dir=clone_dir, branch=branch, base=base, title=title, body=body))
        return "https://github.com/octo/shop/pull/8"


def _run_cli(monkeypatch, tmp_path, script, *extra):
    conv = ScriptedConversation(script)
    monkeypatch.setattr(cli, "build_conversation_factory", lambda p, m: (factory_for(conv), "scripted/model"))
    return cli.main(["github", "octo/shop#7", "--sandbox", "local", "--runs-dir", str(tmp_path), *extra])


def test_issue_to_pull_request(monkeypatch, tmp_path):
    fake = FakeGitHub(monkeypatch)
    assert _run_cli(monkeypatch, tmp_path, FIX_SCRIPT, "--yes") == 0

    [pr] = fake.opened
    assert pr["branch"] == "bugfix-agent/issue-7" and pr["base"] == "main"
    assert pr["title"] == "Fix #7: Bulk discount not applied at exactly 10 units"
    assert pr["body"].startswith("Fixes #7")
    assert "PASS" in pr["body"] and "`edit_file`" in pr["body"] and "scripted/model" in pr["body"]
    # The fix was committed on the new branch in the clone.
    clone = pr["clone_dir"]
    assert "quantity >= min_qty" in (clone / "pricing" / "cart.py").read_text()
    assert "Fixes #7" in _git("log", "-1", "--format=%B", cwd=clone)


def test_no_pr_when_harness_tests_fail(monkeypatch, tmp_path):
    fake = FakeGitHub(monkeypatch)
    lazy = [[("finish", {"summary": "Looks fine to me.", "success": True})]]
    assert _run_cli(monkeypatch, tmp_path, lazy, "--yes") == 1
    assert fake.opened == []


def test_no_pr_without_approval_or_push_access(monkeypatch, tmp_path):
    fake = FakeGitHub(monkeypatch)
    assert _run_cli(monkeypatch, tmp_path, FIX_SCRIPT, "--no-pr") == 0
    # stdin isn't a terminal under pytest, so without --yes it must not open a PR.
    assert _run_cli(monkeypatch, tmp_path, FIX_SCRIPT) == 0
    assert fake.opened == []

    fake = FakeGitHub(monkeypatch, can_push=False)
    assert _run_cli(monkeypatch, tmp_path, FIX_SCRIPT, "--yes") == 0
    assert fake.opened == []
    assert list(tmp_path.glob("*/pr_body.md"))


@pytest.mark.parametrize("name, args, expected", [
    ("run_command", {"command": "python -m pytest -q", "timeout_seconds": 600}, "`python -m pytest -q`"),
    ("search_code", {"path": "", "pattern": "bulk_discount"}, "for `bulk_discount`"),
    ("search_code", {"path": "pricing", "pattern": "x"}, "for `x` in `pricing`"),
    ("read_file", {"path": "pricing/cart.py", "start_line": 1, "end_line": 400}, "`pricing/cart.py` (lines 1–400)"),
    ("read_file", {"line_end": 400, "path": "a.py"}, "`a.py`"),
    ("edit_file", {"path": "a.py", "old_text": "x", "new_text": "y"}, "`a.py`"),
])
def test_describe_call(name, args, expected):
    assert gh.describe_call(name, args) == expected
