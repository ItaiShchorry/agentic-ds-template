---
name: tdd-protocol
description: The TDD phase machine the git hooks enforce (red, green, refactor, docs, showcase, spike), branch tags, a worked example, and the fixes for the most common hook rejections.
---

# tdd-protocol

The phase machine that git hooks enforce (plan/RULES.md §6; scripts/tdd, scripts/hooks/*,
scripts/hooks_impl.py, scripts/audit_tdd.py).

## State machine
Phase lives in `.agent/state/<branch>.json`, set via `scripts/tdd <phase>`.
```
red      only tests/ may change; pre-commit RUNS the changed tests and REJECTS the commit
         unless they FAIL. Message: "red(PR-NN): ...".
green    src/ + tests/ (test edits limited to imports/typos). Changed tests must PASS, and the
         selected fast suite must PASS. Message: "green(PR-NN): ...".
refactor selected suite passes; no changed or removed assert lines in tests/ (added ones are
         fine in a tests-only commit). Message: "refactor(PR-NN): ...".
docs     only *.md / docs/** / plan/** (+ scripts/budgets.toml). Message: "docs(PR-NN): ...".
showcase walkthroughs/** plus the files a showcase PR owns (docs/capabilities.md,
         docs/status.md, docs/memory/**, plan/ROADMAP.md, plan/value/**,
         .claude/skills/showcase/**); no tests run. Phase-S PRs only.
spike    tmp/** and docs/bench/spikes/** only; no tests run. Message: "spike(SPIKE): ...".
         Research-track branches (spike/<id>) only.
```
**"Suite" in the hooks means the selected subset.** green, refactor and pre-push run only the
test files a change can reach: `scripts/test_select.py` diffs the branch against
`merge-base main HEAD` plus the index and walks a static `ast` import graph over `src/{{PACKAGE}}`
and `tests/`. Each run prints what it selected and why, or `full suite; reason: ...` when it fell
back. It falls back to ALL on a conftest.py, pyproject.toml, contracts/, `__init__.py` of the
package, scripts/, data-file or tests/ helper change, a deleted file, a relative import in
tests/, and whenever the merge-base or the graph fails. A file that passed on identical inputs
is skipped except a seeded sample (`scripts/test_cache.py`); a `FLAKY?` line means a test failed
with its inputs unchanged — fix the test, do not retry. **CI always runs the full suite.** Force
it locally with `PROJECT_FULL_SUITE=1 git commit ...`; preview with
`python scripts/test_select.py`. Hook runs queue behind a per-user lock (`scripts/suite_lock.py`).

## Branch tags — what goes inside the parentheses
```
pr-NN-slug            -> PR-NN    a numbered task file, plan/tasks/PR-NN.md
plan/<slug>           -> PLAN     plan expansion / task-file generation; owns no number
spike/<id>            -> SPIKE    research-track report; owns no number
contract-change/topic -> CC       see contract-change/SKILL.md
```
A branch matching none of these cannot commit. `PLAN` and `SPIKE` do not start with `PR-`, so
`audit_pr.py` reports `loc_budget` / `handoff_entry` / `acceptance_match` as skipped. Start
branches with `scripts/new_pr.sh <NN|plan|spike> <slug>`: a hand-made branch skips the
`core.hooksPath` line and every commit then passes unenforced, silently.
`scripts/tdd status` shows the phase and the commit-prefix history.
`python scripts/audit_tdd.py --base main` re-checks the whole branch (CI runs it on every push;
`--replay` re-runs each red commit's tests in a worktree). Rule that trips people up: **at least
one red commit before the first green**, checked across the whole branch history.

## Worked example: a toy clamp(x, lo, hi)
**1. scripts/tdd red** — the failing test, nothing else staged:
```python
# tests/test_clamp.py
from {{PACKAGE}}.util import clamp

def test_clamp_within_range_is_unchanged() -> None:
    assert clamp(5, 0, 10) == 5

def test_clamp_below_low_is_clamped() -> None:
    assert clamp(-1, 0, 10) == 0
```
`git commit -m "red(PR-NN): clamp spec"` passes pre-commit only because `clamp` does not exist
yet, so both tests fail.

**2. scripts/tdd green** — the smallest implementation:
```python
# src/{{PACKAGE}}/util.py
def clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))
```
`git commit -m "green(PR-NN): clamp"` — staged tests pass, selected suite passes.

**3. scripts/tdd refactor** — e.g. a docstring; tests untouched.
`git commit -m "refactor(PR-NN): clamp docstring"`.

## Hook rejections you will hit, and the fix
1. **"staged path(s) outside tests/**"** (red) — you staged a src/ file with your tests.
   `git restore --staged <file>`.
2. **"staged tests passed"** / **"collected no tests"** (red) — your failing test does not fail,
   or imports nothing. Check the assertion exercises behaviour that does not exist yet.
3. **"staged tests did not pass"** / **"selected suite failed"** (green) — the src/ change does
   not satisfy the test yet, or broke another test. Run the file locally until green.
4. **"assert line(s) changed or removed in tests/"** (refactor) — assertion changes belong in a
   red/green pair. An added assert is fine only in a tests-only refactor commit.
5. **Pushing a draft `QUESTION:` PR with failing red tests** — a push whose head is a `red(...)`
   commit skips the pre-push suite (mypy and ruff still run). Commit the red tests last.
6. **"message must start with '<phase>(<tag>): '"** (commit-msg) — wrong phase or tag.
   `scripts/tdd status`; amend only if unpushed, else a fresh commit.
7. **"branch '<name>' matches no tagged shape"** — rename (`git branch -m plan/<slug>`).
8. **"outside docs/showcase/spike scope"** — you are in a scope-only phase with a file outside
   it. Switch phase if the file is legitimate work, or unstage it.
9. **"interpreter resolves <package> to ..."** — another tree's package is on the path. Unset
   PYTHONPATH, or reinstall `pip install -e ".[dev]"` from this worktree.

## See also
`.claude/skills/project-pr/SKILL.md` for how this fits a whole PR.
