"""scripts/claude_hooks.py — Claude Code hook commands (wired in .claude/settings.json).

Each subcommand reads a hook JSON payload from stdin (Claude Code's hook protocol:
tool_name, tool_input.{file_path,command}, cwd, ...) and implements one entry from
.claude/settings.json. Kept separate from tdd_common's git hooks (scripts/hooks_impl.py)
— these run inside a Claude Code session, not at git commit time.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from project_config import CONTRACTS_PREFIX
from tdd_cli import cmd_status
from tdd_common import current_branch, print_handoff, root_dir, run


def _read_payload() -> dict[str, object]:
    raw = sys.stdin.read()
    if not raw.strip():
        return {}
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return {}
    return data if isinstance(data, dict) else {}


def _tool_input(payload: dict[str, object]) -> dict[str, object]:
    tool_input = payload.get("tool_input", {})
    return tool_input if isinstance(tool_input, dict) else {}


def _branch_allows_contracts(branch: str) -> bool:
    return branch.startswith("contract-change/")


def guard_contracts() -> int:
    file_path = _tool_input(_read_payload()).get("file_path")
    if not isinstance(file_path, str) or not file_path:
        return 0
    root = root_dir()
    try:
        rel = Path(file_path).resolve().relative_to(root).as_posix()
    except ValueError:
        return 0
    if not rel.startswith(CONTRACTS_PREFIX):
        return 0
    branch = current_branch(root)
    if _branch_allows_contracts(branch):
        return 0
    print(
        f"frozen zone — {rel} is under contracts/; use a contract-change/<topic> branch. "
        f"See {CONTRACTS_PREFIX}CLAUDE.md.",
        file=sys.stderr,
    )
    return 2


def ruff_fix() -> int:
    file_path = _tool_input(_read_payload()).get("file_path")
    if not isinstance(file_path, str) or not file_path.endswith(".py"):
        return 0
    run([sys.executable, "-m", "ruff", "check", "--fix", file_path], cwd=root_dir(), check=False)
    return 0


def session_start() -> int:
    cmd_status()
    root = root_dir()
    print_handoff(root, current_branch(root))
    return 0


def commit_status() -> int:
    command = _tool_input(_read_payload()).get("command")
    if not isinstance(command, str) or "git commit" not in command:
        return 0
    cmd_status()
    return 0


_INTERPRETER = re.compile(r"python|python3(\.\d+)?|py", re.IGNORECASE)
_SEPARATORS = ";&|()\n"
_HEREDOC = re.compile(r"<<-?\s*(?:'([^']*)'|\"([^\"]*)\"|([^\s;&|()<>]+))")
# Interpreter options that consume the next token as their argument.
_OPTIONS_WITH_ARG = {"-W", "-X", "-Q"}


def _simple_commands(command: str) -> list[str]:
    """Split a shell line into simple commands.

    Quoted text becomes the placeholder word ``Q`` (so ``echo 'python -'`` is inert),
    heredoc bodies are dropped, and ``; & | ( )`` and newlines end a command.
    """
    commands: list[str] = []
    current: list[str] = []
    pending: list[str] = []  # heredoc delimiters awaiting their body
    i, n = 0, len(command)
    while i < n:
        ch = command[i]
        if ch == "\n" and pending:
            i += 1
            while pending and i <= n:
                end = command.find("\n", i)
                line = command[i : end if end != -1 else n]
                i = end + 1 if end != -1 else n + 1
                if line.strip() == pending[0]:
                    pending.pop(0)
            commands.append("".join(current))
            current = []
            continue
        if ch == "\\" and i + 1 < n and (command[i + 1].isalnum() or command[i + 1] in "._"):
            current.append(ch)  # a Windows path separator, not a shell escape
            i += 1
        elif ch == "\\" and i + 1 < n:
            current.append("Q")
            i += 2
        elif ch in "'\"":
            end = i + 1
            while end < n and command[end] != ch:
                end += 2 if ch == '"' and command[end] == "\\" else 1
            # A quoted command word keeps its text, so a quoted interpreter path is seen.
            if "".join(current).strip():
                current.append("Q")
            else:
                current.append("_".join(command[i + 1 : end].split()) or "Q")
            i = end + 1
        elif ch == "<" and command.startswith("<<", i) and not command.startswith("<<<", i):
            match = _HEREDOC.match(command, i)
            if match:
                pending.append(next(g for g in match.groups() if g is not None))
                current.append(" < Q ")
                i = match.end()
            else:
                current.append(ch)
                i += 1
        elif ch in _SEPARATORS:
            commands.append("".join(current))
            current = []
            i += 1
        else:
            current.append(ch)
            i += 1
    commands.append("".join(current))
    return [c for c in commands if c.strip()]


def _program_name(word: str) -> str:
    name = word.replace("\\", "/").rsplit("/", 1)[-1]
    return name[:-4] if name.lower().endswith(".exe") else name


def _strip_prefix(words: list[str]) -> list[str]:
    """Drop ``env``, ``timeout N`` and ``uv run`` (with their options) before the program."""
    while words:
        name = _program_name(words[0])
        rest = words[1:]
        if name == "uv" and rest[:1] == ["run"]:
            rest = rest[1:]
        elif name == "timeout":
            while rest and rest[0].startswith("-"):
                rest = rest[1:]
            rest = rest[1:]  # the duration
        elif name not in {"env", "nohup", "command", "exec"}:
            return words
        while rest and (rest[0].startswith("-") or re.fullmatch(r"[A-Za-z_]\w*=\S*", rest[0])):
            rest = rest[1:]
        words = rest
    return words


def _reads_script_from_stdin(words: list[str]) -> bool:
    """True when ``words`` is a Python interpreter invoked with ``-`` as its script."""
    words = _strip_prefix([w for w in words if not re.fullmatch(r"[A-Za-z_]\w*=\S*", w)])
    if not words:
        return False
    if not _INTERPRETER.fullmatch(_program_name(words[0])):
        return False
    skip = False
    for word in words[1:]:
        if skip:
            skip = False
        elif word == "-" or word.startswith("-<"):
            return True
        elif word in _OPTIONS_WITH_ARG:
            skip = True
        elif word[0] in "<>" or word[0].isdigit() and ">" in word:
            return False  # redirection: no more interpreter arguments
        elif word.startswith(("-c", "-m")) or not word.startswith("-"):
            return False  # inline code, a module or a script file
    return False


def runs_python_stdin(command: str) -> bool:
    """True when any simple command in ``command`` runs ``python -`` (script from stdin)."""
    return any(_reads_script_from_stdin(c.split()) for c in _simple_commands(command))


def guard_python_stdin() -> int:
    command = _tool_input(_read_payload()).get("command")
    if not isinstance(command, str) or not runs_python_stdin(command):
        return 0
    print(
        "python - (script from stdin) can hang or loop under an agent shell: write the script "
        "to a file under tmp/ or .agent/ and run `python file.py`, or use `python -c`. "
        "See docs/memory/gotchas.md.",
        file=sys.stderr,
    )
    return 2


def main(argv: list[str]) -> int:
    dispatch = {
        "guard-contracts": guard_contracts,
        "ruff-fix": ruff_fix,
        "session-start": session_start,
        "commit-status": commit_status,
        "guard-python-stdin": guard_python_stdin,
    }
    fn = dispatch.get(argv[0]) if argv else None
    if fn is None:
        print(
            "usage: claude_hooks.py "
            "<guard-contracts|ruff-fix|session-start|commit-status|guard-python-stdin>",
            file=sys.stderr,
        )
        return 2
    return fn()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
