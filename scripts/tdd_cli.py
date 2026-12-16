"""scripts/tdd_cli.py — `scripts/tdd <phase>|status` (plan/RULES.md #6)."""

from __future__ import annotations

import sys

from tdd_common import (
    PHASES,
    REMINDER,
    commit_prefix_history,
    current_branch,
    read_phase,
    root_dir,
    write_phase,
)


def cmd_status() -> int:
    root = root_dir()
    branch = current_branch(root)
    phase = read_phase(root, branch)
    history = commit_prefix_history(root, branch)
    print(f"branch: {branch}")
    print(f"phase: {phase or 'unset'}")
    print(f"history: {' -> '.join(history) if history else '(no commits yet)'}")
    print(REMINDER)
    return 0


def main(argv: list[str]) -> int:
    if len(argv) != 1 or argv[0] not in (*PHASES, "status"):
        print("usage: scripts/tdd <red|green|refactor|docs|showcase|spike|status>", file=sys.stderr)
        return 2
    if argv[0] == "status":
        return cmd_status()
    root = root_dir()
    branch = current_branch(root)
    write_phase(root, branch, argv[0])
    print(f"phase set to '{argv[0]}' on branch '{branch}'")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
