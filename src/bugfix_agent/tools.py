"""The tools the agent can call, and the code that runs them in the sandbox."""

from __future__ import annotations

import re
import shlex

from .llm import ToolCall, ToolResult, ToolSpec
from .sandbox import Sandbox, SandboxError, normalize_path

READ_LIMIT_LINES = 400

TOOL_SPECS: list[ToolSpec] = [
    ToolSpec(
        name="list_files",
        description="List files and directories in the repository (skips .git and caches).",
        parameters={
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Directory relative to the repo root. Default '.'."},
                "max_depth": {"type": "integer", "description": "How deep to recurse. Default 3."},
            },
            "required": [],
        },
    ),
    ToolSpec(
        name="read_file",
        description=(
            f"Read a text file with line numbers. Shows at most {READ_LIMIT_LINES} lines per call; "
            "use start_line/end_line for longer files."
        ),
        parameters={
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "File path relative to the repo root."},
                "start_line": {"type": "integer", "description": "First line to show (1-based)."},
                "end_line": {"type": "integer", "description": "Last line to show (inclusive)."},
            },
            "required": ["path"],
        },
    ),
    ToolSpec(
        name="search_code",
        description="Search file contents with an extended regex (grep -rnE). Returns file:line:text matches.",
        parameters={
            "type": "object",
            "properties": {
                "pattern": {"type": "string", "description": "Extended regular expression."},
                "path": {"type": "string", "description": "Directory or file to search. Default '.'."},
            },
            "required": ["pattern"],
        },
    ),
    ToolSpec(
        name="edit_file",
        description=(
            "Replace an exact piece of text in a file. old_text must match the file exactly "
            "(including indentation) and appear exactly once; include surrounding lines to make it unique."
        ),
        parameters={
            "type": "object",
            "properties": {
                "path": {"type": "string"},
                "old_text": {"type": "string", "description": "Exact text to replace."},
                "new_text": {"type": "string", "description": "Replacement text."},
            },
            "required": ["path", "old_text", "new_text"],
        },
    ),
    ToolSpec(
        name="write_file",
        description="Create a file, or overwrite one with complete new content. Prefer edit_file for changes.",
        parameters={
            "type": "object",
            "properties": {
                "path": {"type": "string"},
                "content": {"type": "string", "description": "The full file content."},
            },
            "required": ["path", "content"],
        },
    ),
    ToolSpec(
        name="run_command",
        description=(
            "Run a bash command from the repo root inside the sandbox (no network access). "
            "Use it to run tests or a script that reproduces the bug. Long output is truncated."
        ),
        parameters={
            "type": "object",
            "properties": {
                "command": {"type": "string"},
                "timeout_seconds": {"type": "integer", "description": "Default 120, max 600."},
            },
            "required": ["command"],
        },
    ),
    ToolSpec(
        name="finish",
        description=(
            "End the task. Call it once the fix is in place and the tests pass, "
            "or when you are confident you cannot fix the issue."
        ),
        parameters={
            "type": "object",
            "properties": {
                "summary": {"type": "string", "description": "Root cause and what you changed."},
                "success": {"type": "boolean", "description": "True if you believe the issue is fixed."},
            },
            "required": ["summary", "success"],
        },
    ),
]


OUTLINE_SPEC = ToolSpec(
    name="outline",
    description=(
        "Show the structure of Python code without reading whole files: every class, function "
        "and method with its line number and arguments. Give a file or a directory. Use it to "
        "find where something is defined, then read_file just those lines."
    ),
    parameters={
        "type": "object",
        "properties": {
            "path": {"type": "string", "description": "A .py file or a directory. Default '.'."},
        },
        "required": [],
    },
)

# Runs inside the sandbox with its own Python, so it sees the agent's current edits.
OUTLINE_SCRIPT = r"""
import ast, os, sys
SKIP = {".git", "__pycache__", ".pytest_cache", ".venv", "venv", "node_modules", "_hidden_tests"}
root = sys.argv[1]
if os.path.isfile(root):
    files = [root]
else:
    files = []
    for d, dirs, names in os.walk(root):
        dirs[:] = sorted(x for x in dirs if x not in SKIP and not x.endswith(".egg-info"))
        files += [os.path.join(d, n) for n in sorted(names) if n.endswith(".py")]
def sig(fn):
    a = fn.args
    names = [x.arg for x in a.posonlyargs + a.args]
    if a.vararg: names.append("*" + a.vararg.arg)
    names += [x.arg for x in a.kwonlyargs]
    if a.kwarg: names.append("**" + a.kwarg.arg)
    return "(" + ", ".join(names) + ")"
def walk(nodes, depth):
    for n in nodes:
        if isinstance(n, ast.ClassDef):
            print(f"{n.lineno:>6}  {'    ' * depth}class {n.name}")
            walk(n.body, depth + 1)
        elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            print(f"{n.lineno:>6}  {'    ' * depth}def {n.name}{sig(n)}")
            walk(n.body, depth + 1)  # nested functions, e.g. decorator wrappers
for path in files:
    rel = os.path.relpath(path)
    try:
        tree = ast.parse(open(path, encoding="utf-8", errors="replace").read())
    except SyntaxError as e:
        print(f"{rel}: syntax error on line {e.lineno}")
        continue
    defs = [n for n in tree.body if isinstance(n, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))]
    if not defs:
        if len(files) == 1:
            print(f"{rel}  (no classes or functions)")
        continue
    print(rel)
    walk(tree.body, 1)
"""


# read_file shows lines as "   12| code"; models sometimes copy that prefix into edits.
LINE_NUMBER_PREFIX = re.compile(r"^ *\d+\| ?", re.M)


def strip_line_numbers(text: str) -> str | None:
    """`text` without read_file line numbers, if every non-blank line has one; else None."""
    lines = [line for line in text.splitlines() if line.strip()]
    if not lines or not all(LINE_NUMBER_PREFIX.match(line) for line in lines):
        return None
    return LINE_NUMBER_PREFIX.sub("", text)


class ToolError(Exception):
    """A problem the model should see and recover from."""


def truncate(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    head = int(limit * 0.4)
    tail = limit - head
    cut = len(text) - limit
    return f"{text[:head]}\n\n... [{cut} characters truncated] ...\n\n{text[-tail:]}"


def _numbered(lines: list[str], first: int) -> str:
    return "\n".join(f"{i:>5}| {line}" for i, line in enumerate(lines, start=first))


class ToolExecutor:
    def __init__(
        self,
        sandbox: Sandbox,
        *,
        command_timeout: int = 120,
        max_output_chars: int = 12_000,
        fix_line_numbers: bool = False,
    ):
        self.sandbox = sandbox
        self.command_timeout = command_timeout
        self.max_output_chars = max_output_chars
        self.fix_line_numbers = fix_line_numbers  # the `edit_hints` feature

    def execute(self, call: ToolCall) -> ToolResult:
        if call.parse_error:
            return ToolResult(call.id, call.name, call.parse_error, is_error=True)
        handler = getattr(self, f"_tool_{call.name}", None)
        if handler is None or call.name == "finish":
            return ToolResult(call.id, call.name, f"Unknown tool: {call.name}", is_error=True)
        try:
            output = handler(**call.arguments)
            return ToolResult(call.id, call.name, truncate(output, self.max_output_chars))
        except TypeError as e:  # wrong / missing arguments
            return ToolResult(call.id, call.name, self._bad_args_message(call, e), is_error=True)
        except (ToolError, SandboxError, FileNotFoundError, OSError) as e:
            return ToolResult(call.id, call.name, str(e), is_error=True)

    @staticmethod
    def _bad_args_message(call: ToolCall, error: TypeError) -> str:
        spec = next((t for t in [*TOOL_SPECS, OUTLINE_SPEC] if t.name == call.name), None)
        if spec is None:
            return f"Bad arguments for {call.name}: {error}"
        props = spec.parameters.get("properties", {})
        required = set(spec.parameters.get("required", []))
        valid = ", ".join(f"{p} (required)" if p in required else p for p in props)
        unknown = sorted(set(call.arguments) - set(props))
        missing = sorted(required - set(call.arguments))
        parts = [f"Bad arguments for {call.name}."]
        if unknown:
            parts.append(f"Unknown: {', '.join(unknown)}.")
        if missing:
            parts.append(f"Missing: {', '.join(missing)}.")
        parts.append(f"Valid arguments: {valid}.")
        return " ".join(parts)

    # -- tools ------------------------------------------------------------
    def _tool_list_files(self, path: str = ".", max_depth: int = 3) -> str:
        rel = normalize_path(path)
        prune = " -o ".join(f"-name {shlex.quote(d)}" for d in sorted(
            {".git", "__pycache__", ".pytest_cache", ".venv", "venv", "node_modules", "*.egg-info"}
        ))
        depth = max(1, min(int(max_depth), 8))
        cmd = (
            f"find {shlex.quote(rel)} -mindepth 1 -maxdepth {depth} \\( {prune} \\) -prune "
            f"-o \\( -type d -printf '%p/\\n' \\) -o -print | sed 's|^\\./||' | sort | head -n 500"
        )
        res = self.sandbox.exec(cmd, timeout=30)
        if res.exit_code != 0:
            raise ToolError(res.output.strip() or f"Cannot list {rel}")
        return res.output.strip() or "(empty directory)"

    def _tool_outline(self, path: str = ".") -> str:
        rel = normalize_path(path)
        res = self.sandbox.exec(f"python3 -c {shlex.quote(OUTLINE_SCRIPT)} {shlex.quote(rel)}", timeout=60)
        if res.exit_code != 0:
            raise ToolError(res.output.strip() or f"Cannot outline {rel}")
        return res.output.strip() or "No Python files found."

    def _tool_read_file(self, path: str, start_line: int | None = None, end_line: int | None = None) -> str:
        lines = self.sandbox.read_file(path).splitlines()
        total = len(lines)
        start = max(1, int(start_line or 1))
        end = min(total, int(end_line) if end_line else start + READ_LIMIT_LINES - 1)
        end = min(end, start + READ_LIMIT_LINES - 1)
        if total == 0:
            return "(empty file)"
        if start > total:
            raise ToolError(f"{path} has only {total} lines.")
        body = _numbered(lines[start - 1 : end], start)
        if start > 1 or end < total:
            body += f"\n\n[showing lines {start}-{end} of {total}]"
        return body

    def _tool_search_code(self, pattern: str, path: str = ".") -> str:
        rel = normalize_path(path)
        excludes = " ".join(
            f"--exclude-dir={d}" for d in (".git", "__pycache__", ".pytest_cache", ".venv", "venv", "node_modules")
        )
        cmd = f"grep -rnE -I {excludes} -- {shlex.quote(pattern)} {shlex.quote(rel)} | head -n 200"
        res = self.sandbox.exec(cmd, timeout=60)
        out = res.output.strip()
        return out or "No matches."

    def _tool_edit_file(self, path: str, old_text: str, new_text: str) -> str:
        content = self.sandbox.read_file(path)
        count = content.count(old_text)
        note = ""
        if count == 0 and self.fix_line_numbers:
            cleaned = strip_line_numbers(old_text)
            if cleaned is not None:
                if content.count(cleaned) == 0:
                    raise ToolError(
                        f"old_text was not found in {path}. It includes the line numbers that read_file "
                        "shows (like '   12| '); those aren't part of the file, so leave them out."
                    )
                old_text, count = cleaned, content.count(cleaned)
                new_text = strip_line_numbers(new_text) or new_text
                note = ("Note: your edit included read_file's line numbers ('   12| '), which aren't part "
                        "of the file. I removed them; leave them out next time.\n")
        if count == 0:
            raise ToolError(
                f"old_text was not found in {path}. Re-read the file and copy the text exactly, "
                "including whitespace."
            )
        if count > 1:
            raise ToolError(f"old_text appears {count} times in {path}. Include more surrounding lines.")
        updated = content.replace(old_text, new_text, 1)
        self.sandbox.write_file(path, updated)

        # Show the edited region so the model can check its work.
        start_line = content[: content.index(old_text)].count("\n") + 1
        new_lines = updated.splitlines()
        lo = max(1, start_line - 3)
        hi = min(len(new_lines), start_line + new_text.count("\n") + 3)
        return note + f"Edited {path}. Lines {lo}-{hi} now read:\n" + _numbered(new_lines[lo - 1 : hi], lo)

    def _tool_write_file(self, path: str, content: str) -> str:
        self.sandbox.write_file(path, content)
        return f"Wrote {path} ({len(content.splitlines())} lines)."

    def _tool_run_command(self, command: str, timeout_seconds: int | None = None) -> str:
        timeout = max(1, min(int(timeout_seconds or self.command_timeout), 600))
        res = self.sandbox.exec(command, timeout=timeout)
        status = "TIMED OUT" if res.timed_out else f"exit code {res.exit_code}"
        return f"[{status}]\n{res.output}"
