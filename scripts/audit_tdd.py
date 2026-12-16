"""scripts/audit_tdd.py — audit a branch's TDD commit history (plan/RULES.md #6)."""

from __future__ import annotations

import argparse
import sys
import tempfile
from pathlib import Path

from tdd_common import (
    PREFIX_RE,
    docs_path_allowed,
    root_dir,
    run,
    showcase_path_allowed,
    spike_path_allowed,
)


def branch_commits(root: Path, base: str) -> list[str]:
    result = run(["git", "rev-list", "--reverse", f"{base}..HEAD"], cwd=root, check=False)
    if result.returncode != 0:
        return []
    return [line for line in result.stdout.splitlines() if line]


def commit_subject(root: Path, sha: str) -> str:
    return run(["git", "log", "-1", "--format=%s", sha], cwd=root).stdout.strip()


def commit_files(root: Path, sha: str) -> list[str]:
    # Not `--relative`: it hides what lies outside a nested project dir (a stray toplevel
    # patch once passed that way). Paths come toplevel-relative; strip the project prefix and
    # spell anything outside it `../...`, as test_select.changed_paths does.
    prefix = run(["git", "rev-parse", "--show-prefix"], cwd=root).stdout.strip()
    out = run(["git", "diff-tree", "--no-commit-id", "--name-only", "-r", sha], cwd=root).stdout
    paths = [line for line in out.splitlines() if line]
    return [p[len(prefix) :] if p.startswith(prefix) else f"../{p}" for p in paths]


def audit(root: Path, base: str) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    commits = branch_commits(root, base)
    seen_red = False
    for sha in commits:
        subject = commit_subject(root, sha)
        m = PREFIX_RE.match(subject)
        if not m:
            errors.append(f"{sha[:8]}: invalid prefix grammar: '{subject}'")
            continue
        phase = m.group(1)
        files = commit_files(root, sha)
        outside = [f for f in files if f.startswith("../")]
        if outside:
            # Every phase: a stray toplevel patch once rode in a green commit.
            errors.append(
                f"{sha[:8]}: {phase} commit touches path(s) outside the project: {outside}"
            )
        if phase == "red":
            bad = [f for f in files if not f.startswith("tests/")]
            if bad:
                errors.append(f"{sha[:8]}: red commit touches non-tests/ path(s): {bad}")
            seen_red = True
        elif phase == "green":
            if not seen_red:
                errors.append(
                    f"{sha[:8]}: green commit with no preceding red commit on this branch"
                )
        elif phase == "docs":
            bad = [f for f in files if not docs_path_allowed(f)]
            if bad:
                errors.append(f"{sha[:8]}: docs commit touches non-docs path(s): {bad}")
        elif phase == "showcase":
            bad = [f for f in files if not showcase_path_allowed(f)]
            if bad:
                errors.append(f"{sha[:8]}: showcase commit touches non-showcase path(s): {bad}")
        elif phase == "spike":
            bad = [f for f in files if not spike_path_allowed(f)]
            if bad:
                errors.append(f"{sha[:8]}: spike commit touches non-spike path(s): {bad}")
    return commits, errors


def replay_red(root: Path, sha: str, files: list[str]) -> str | None:
    test_files = [f for f in files if f.startswith("tests/") and f.endswith(".py")]
    if not test_files:
        return None
    with tempfile.TemporaryDirectory() as tmp:
        wt = Path(tmp) / "wt"
        add = run(["git", "worktree", "add", "--detach", str(wt), sha], cwd=root, check=False)
        if add.returncode != 0:
            return f"{sha[:8]}: --replay could not create a worktree: {add.stderr.strip()}"
        try:
            result = run(
                [sys.executable, "-m", "pytest", "-q", "--tb=no", *test_files], cwd=wt, check=False
            )
            if result.returncode in (0, 5):
                return (
                    f"{sha[:8]}: --replay found staged tests did not fail "
                    f"(exit {result.returncode})"
                )
        finally:
            run(["git", "worktree", "remove", "--force", str(wt)], cwd=root, check=False)
    return None


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="main")
    parser.add_argument("--replay", action="store_true")
    args = parser.parse_args(argv)

    root = root_dir()
    commits, errors = audit(root, args.base)
    if args.replay:
        for sha in commits:
            m = PREFIX_RE.match(commit_subject(root, sha))
            if m and m.group(1) == "red":
                err = replay_red(root, sha, commit_files(root, sha))
                if err:
                    errors.append(err)

    if errors:
        print("tdd-audit: FAIL")
        for e in errors:
            print(f"  - {e}")
        return 1
    print(f"tdd-audit: PASS ({len(commits)} commit(s) audited)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
