"""Build a unified diff between the original repo and the agent's workspace."""

from __future__ import annotations

import difflib
from pathlib import Path

from .sandbox import IGNORED_DIRS


def _files(root: Path) -> set[str]:
    out = set()
    for p in root.rglob("*"):
        rel = p.relative_to(root)
        if any(part in IGNORED_DIRS or part.endswith(".egg-info") for part in rel.parts):
            continue
        if p.is_file():
            out.add(rel.as_posix())
    return out


def _read(path: Path) -> list[str] | None:
    try:
        return path.read_text().splitlines(keepends=True)
    except UnicodeDecodeError:
        return None


def diff_trees(before: Path, after: Path) -> str:
    """Unified diff (git-style a/ b/ paths) of every text file that changed."""
    chunks: list[str] = []
    for rel in sorted(_files(before) | _files(after)):
        a, b = before / rel, after / rel
        a_lines = _read(a) if a.exists() else []
        b_lines = _read(b) if b.exists() else []
        if a_lines is None or b_lines is None:
            if not (a.exists() and b.exists() and a.read_bytes() == b.read_bytes()):
                chunks.append(f"Binary file {rel} changed\n")
            continue
        if a_lines == b_lines:
            continue
        for lines in (a_lines, b_lines):
            if lines and not lines[-1].endswith("\n"):
                lines[-1] += "\n\\ No newline at end of file\n"
        chunks.extend(
            difflib.unified_diff(
                a_lines,
                b_lines,
                fromfile=f"a/{rel}" if a.exists() else "/dev/null",
                tofile=f"b/{rel}" if b.exists() else "/dev/null",
            )
        )
    return "".join(chunks)
