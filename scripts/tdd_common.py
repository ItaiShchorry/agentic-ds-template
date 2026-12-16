"""scripts/tdd_common.py — shared TDD-machinery helpers (plan/RULES.md #6)."""

from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path

PHASES = ("red", "green", "refactor", "docs", "showcase", "spike")

# Git sets these for hook processes; leaving them in a child's environment
# makes any git command that child runs (directly, or transitively via a
# pytest subprocess that itself drives scratch git repos) ignore its own
# cwd and silently operate on the *outer* repo instead. Strip them.
_GIT_ENV_LEAKS = (
    "GIT_DIR",
    "GIT_WORK_TREE",
    "GIT_INDEX_FILE",
    "GIT_PREFIX",
    "GIT_OBJECT_DIRECTORY",
    "GIT_COMMON_DIR",
)

PREFIX_RE = re.compile(r"^(red|green|refactor|docs|showcase|spike)\(([^)]+)\):\s")

REMINDER = "\n".join(
    [
        "TDD protocol (plan/RULES.md #6):",
        "  red      tests/ only; commit REJECTED unless the staged tests FAIL.",
        "  green    src/+tests/; staged tests + fast suite must PASS.",
        "  refactor full suite PASS; no staged assert-line changes in tests/.",
        "  docs     *.md / docs/** / plan/** only. >=1 red before first green.",
        "  showcase walkthroughs/** + showcase files only; no tests run. Phase-S PRs.",
        "  spike    tmp/** + docs/bench/spikes/** only; no tests run. Research track.",
    ]
)


def run(
    cmd: list[str], cwd: Path | None = None, check: bool = True, *, keep_index: bool = False
) -> subprocess.CompletedProcess[str]:
    env = {k: v for k, v in os.environ.items() if k not in _GIT_ENV_LEAKS}
    # `keep_index`: for a git call that must read what is really being committed. A
    # pre-commit hook under `git commit -a` or `git commit <path>` is handed a temporary
    # index through GIT_INDEX_FILE, and it is the only place that content is visible; with
    # it stripped, `git diff --cached` reads the real index and reports the wrong files.
    # git may pass it relative to the hook's cwd, so it is made absolute here.
    index = os.environ.get("GIT_INDEX_FILE")
    if keep_index and index:
        env["GIT_INDEX_FILE"] = str(Path(index).resolve())
    # Python validates a cached .pyc on (source mtime truncated to whole seconds, source
    # size) — neither changes when red's `assert 1 == 2` becomes green's `assert 1 == 1`
    # a moment later, so the hook's pytest can execute the *previous* commit's bytecode
    # and reject a staged test that passes. That edit is the red -> green step this
    # protocol mandates, so the collision is routine, not exotic; it is timing-dependent,
    # so it surfaced only on fast CI runners, about half of all runs. Writing no bytecode
    # leaves nothing stale to reuse.
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return subprocess.run(cmd, cwd=cwd, text=True, capture_output=True, check=check, env=env)


def root_dir() -> Path:
    # Anchored on this file's own location (scripts/tdd_common.py), not on
    # `git rev-parse --show-toplevel`: some checkouts nest the project one
    # directory below the git toplevel, and hooks must resolve paths that
    # work regardless of the invoking shell's cwd or that quirk.
    return Path(__file__).resolve().parent.parent


def current_branch(root: Path) -> str:
    return run(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=root).stdout.strip()


def state_file(root: Path, branch: str) -> Path:
    return root / ".agent" / "state" / f"{branch}.json"


def read_phase(root: Path, branch: str) -> str | None:
    f = state_file(root, branch)
    if not f.exists():
        return None
    data = json.loads(f.read_text())
    phase = data.get("phase")
    return phase if isinstance(phase, str) else None


def write_phase(root: Path, branch: str, phase: str) -> None:
    f = state_file(root, branch)
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps({"phase": phase}))


# A plan artifact that lives outside plan/ only because a script reads it: budgets.toml is
# the LOC column of plan/ROADMAP.md (its own header says so), and a plan-expansion PR sets
# both in one commit. Without the exemption those budgets can land in no honest phase —
# docs forbids the path, green demands a preceding red a docs-only PR has no reason to
# make — leaving executors to declare their own, and a self-declared budget cannot be
# overshot. One named file, never the scripts/ directory.
_PLAN_ARTIFACTS_OUTSIDE_PLAN = ("scripts/budgets.toml",)


def docs_path_allowed(f: str) -> bool:
    return (
        f.endswith(".md")
        or f.startswith("docs/")
        or f.startswith("plan/")
        or f in _PLAN_ARTIFACTS_OUTSIDE_PLAN
    )


# Consumer code about the library and the files a showcase PR owns — never library code or
# tooling. An allowlist: a path is showcase-scoped only if named here.
_SHOWCASE_PREFIXES = (
    "walkthroughs/",
    "docs/memory/",
    "plan/value/",
    ".claude/skills/showcase/",
)
_SHOWCASE_FILES = ("docs/capabilities.md", "docs/status.md", "plan/ROADMAP.md")


def showcase_path_allowed(f: str) -> bool:
    return f.startswith(_SHOWCASE_PREFIXES) or f in _SHOWCASE_FILES


# The research track (docs/agents/ORCHESTRATOR.md §Two tracks): scratch scripts under tmp/
# (git-ignored, so only a force-added file ever reaches a commit) and the spike report with its
# committed inputs. Never library code, never tests: a spike that needs either is a task file.
_SPIKE_PREFIXES = ("tmp/", "docs/bench/spikes/")


def spike_path_allowed(f: str) -> bool:
    return f.startswith(_SPIKE_PREFIXES)


def expected_tag(branch: str) -> str | None:
    if branch.startswith("contract-change/"):
        return "CC"
    # plan/<slug>: a plan-expansion PR (a milestone design session lands as one
    # reviewed PR). It owns no PR-NN, so a 'pr-NN-slug'
    # branch would have to steal a number a real task file will need. PLAN does not start
    # with "PR-", which is exactly what audit_pr.py's _pr_number checks before running the
    # task-keyed checks (task file, HANDOFF entry, LOC budget) — so those skip themselves.
    if branch.startswith("plan/"):
        return "PLAN"
    # spike/<id>: a research-track branch. It owns no PR number either, so the task-keyed
    # audit checks skip themselves exactly as they do for PLAN.
    if branch.startswith("spike/"):
        return "SPIKE"
    m = re.match(r"pr-(\d+)-", branch)
    if m:
        return f"PR-{m.group(1)}"
    return None


HANDOFF_DIR = "docs/memory/handoff"
HANDOFF_ARCHIVE = "docs/memory/HANDOFF.md"
DECISIONS_DIR = "docs/memory/decisions"


def handoff_file(branch: str) -> str:
    """`docs/memory/handoff/` filename for `branch` (per-branch files, not a shared ledger).

    Keyed by the BRANCH, not by `expected_tag`: that collapses every `contract-change/*`
    to "CC" and every `plan/*` to "PLAN", so two concurrent branches of the same shape
    would land on one filename — the collision this layout exists to prevent.
    """
    return branch.replace("/", "-") + ".md"


def decisions_file(branch: str) -> str:
    """`docs/memory/decisions/` filename for `branch` (per-branch ledger): same rule as
    `handoff_file`, so a branch's two ledger files share one name."""
    return handoff_file(branch)


def read_handoff(root: Path, branch: str) -> tuple[str, str] | None:
    """(text, source-path) for `branch`'s handoff: its own file, else the archive.

    The archive fallback is not politeness — a project that kept a single rolling HANDOFF.md
    before adopting per-branch files can still re-audit its old branches. Both reads are
    explicitly utf-8: the entry heading separator is an em-dash, and a locale-encoded
    read mangles it into a regex miss (docs/memory/gotchas.md).
    """
    own = root / HANDOFF_DIR / handoff_file(branch)
    if own.exists():
        return own.read_text(encoding="utf-8"), f"{HANDOFF_DIR}/{handoff_file(branch)}"
    archive = root / HANDOFF_ARCHIVE
    if archive.exists():
        return archive.read_text(encoding="utf-8"), HANDOFF_ARCHIVE
    return None


def print_handoff(root: Path, branch: str) -> None:
    """Surface the baton for `branch`: its own file whole, else a one-line pointer.

    A branch's own file is short by construction, so it is printed in full. In this template
    `HANDOFF.md` holds the template and the rules, not a rolling archive, so a branch with no
    file of its own gets a pointer instead of the template's text.
    """
    found = read_handoff(root, branch)
    if found is None or found[1] == HANDOFF_ARCHIVE:
        print(
            f"(no handoff yet for '{branch}': write {HANDOFF_DIR}/{handoff_file(branch)}; "
            f"template in {HANDOFF_ARCHIVE})"
        )
        return
    print(found[0])


def staged_files(root: Path) -> list[str]:
    # --relative: `git diff --name-only` reports paths relative to the repo's
    # true toplevel by default, which differs from `root` whenever the project
    # is checked out below the git toplevel (e.g. a monorepo subdirectory).
    out = run(
        ["git", "diff", "--cached", "--name-only", "--no-renames", "--relative"],
        cwd=root,
        keep_index=True,
    ).stdout
    return [line for line in out.splitlines() if line]


def commit_prefix_history(root: Path, branch: str, base: str = "main") -> list[str]:
    if branch == base:
        return []
    result = run(["git", "rev-list", "--reverse", f"{base}..HEAD"], cwd=root, check=False)
    if result.returncode != 0:
        return []
    history = []
    for sha in (line for line in result.stdout.splitlines() if line):
        subject = run(["git", "log", "-1", "--format=%s", sha], cwd=root).stdout.strip()
        m = PREFIX_RE.match(subject)
        history.append(f"{m.group(1)}({m.group(2)})" if m else f"INVALID:{subject[:30]}")
    return history
