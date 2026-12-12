"""Turn a saved agent run into the data file that drives the website's replay.

    python scripts/export_demo.py runs/<run-dir> \
        --issue https://github.com/OWNER/REPO/issues/1 \
        --pr https://github.com/OWNER/REPO/pull/2

Writes site/demo-run.json (then `python3 site/build.py`). Everything shown on the page comes from the real run;
long outputs are shortened, never rewritten.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from bugfix_agent import github as gh

SITE = Path(__file__).resolve().parent.parent / "site"


def shorten(text: str, head: int = 6, tail: int = 4) -> list[str]:
    lines = text.rstrip("\n").splitlines()
    if len(lines) <= head + tail + 1:
        return lines
    return [*lines[:head], f"… {len(lines) - head - tail} more lines …", *(lines[-tail:] if tail else [])]


def failing_tests(text: str) -> list[str]:
    """pytest failure output: the progress line, the first assertion, and the summary."""
    lines = text.rstrip("\n").splitlines()
    first_e = next((i for i, l in enumerate(lines) if l.startswith("E ")), None)
    if first_e is None:
        return shorten(text)
    summary = [l for l in lines if l.startswith("FAILED ")] + lines[-1:]
    return [*lines[:2], "…", *lines[first_e - 1 : first_e + 2], "…", *summary]


def window(text: str, needle: str, radius: int = 3) -> list[str]:
    """Lines around the first line containing `needle` (falls back to shorten())."""
    lines = text.rstrip("\n").splitlines()
    for i, line in enumerate(lines):
        if needle and needle in line:
            lo, hi = max(0, i - radius), min(len(lines), i + radius + 1)
            return (["…"] if lo else []) + lines[lo:hi] + (["…"] if hi < len(lines) else [])
    return shorten(text)


def first_changed_line(old: str, new: str) -> str:
    for a, b in zip(old.splitlines(), new.splitlines()):
        if a != b:
            return a.strip()
    return ""


def label(name: str, args: dict) -> str:
    if name == "run_command":
        return f"$ {args.get('command', '')}"
    return f"{name}  {gh.describe_call(name, args).replace('`', '')}".rstrip()


def build(run_dir: Path, issue_url: str, pr_url: str) -> dict:
    result = json.loads((run_dir / "result.json").read_text())
    trajectory = json.loads((run_dir / "trajectory.json").read_text())
    patch = (run_dir / "patch.diff").read_text()

    # What the agent is about to change, so file reads can show the relevant lines.
    focus = {}
    for rec in trajectory:
        for call in rec["tool_calls"]:
            if call["name"] == "edit_file":
                a = call["arguments"]
                focus.setdefault(a.get("path"), first_changed_line(a.get("old_text", ""), a.get("new_text", "")))

    steps = []
    for rec in trajectory:
        text = (rec.get("text") or "").strip()
        if text and not rec["tool_calls"]:
            steps.append({"step": rec["step"], "kind": "say", "lines": [text.split("\n\n")[0].strip()]})
        for call, res in zip(rec["tool_calls"], rec["results"] or [{}] * len(rec["tool_calls"])):
            name, args = call["name"], call["arguments"]
            content = res.get("content", "")
            if name == "finish":
                steps.append({"step": rec["step"], "kind": "finish", "label": "finish",
                              "lines": [str(args.get("summary", ""))]})
                continue
            if name == "read_file" and not res.get("is_error"):
                lines = window(content, focus.get(args.get("path"), ""))
            elif name == "run_command" and content.startswith("[exit code 1]"):
                lines = failing_tests(content)
            elif name == "edit_file" and not res.get("is_error"):
                lines = [l for l in patch.splitlines() if not l.startswith(("---", "+++"))]
            else:
                lines = shorten(content)
            steps.append({"step": rec["step"], "kind": "tool", "label": label(name, args),
                          "error": bool(res.get("is_error")), "lines": lines})

    repo, number = gh.parse_issue_ref(issue_url)
    issue = gh.fetch_issue(repo, number)
    a = result["agent"]
    return {
        "issue": {"title": issue.title, "number": issue.number, "url": issue.url, "body": issue.body},
        "pr": pr_url,
        "model": result["model"],
        "stats": {"steps": a["steps"], "seconds": round(a["duration_s"]),
                  "input_tokens": a["input_tokens"], "output_tokens": a["output_tokens"]},
        "steps": steps,
        "verify": shorten(result["test_output"], 2, 2),
        "tests_passed": result["tests_passed"],
    }


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("run_dir", type=Path)
    p.add_argument("--issue", required=True)
    p.add_argument("--pr", required=True)
    args = p.parse_args()
    data = build(args.run_dir, args.issue, args.pr)
    out = SITE / "demo-run.json"
    out.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    print(f"Wrote {out} ({len(data['steps'])} steps)")


if __name__ == "__main__":
    main()
