# RULES — executor rules (read at the start of every task)

## 1. Work order
- Tasks come from `plan/ROADMAP.md`; execute in dependency order; never merge, split, reorder
  or skip a task on your own.
- One PR = one branch = one session's focus. Branch `pr-NN-short-slug` (plan expansion:
  `plan/<slug>`; research: `spike/<id>`; contract changes: `contract-change/<topic>`).
- PRs with **no dependency between them may execute concurrently**, each in its own git
  worktree (`plan/PARALLEL_GUIDE.md`; `.agent/` is not branch-keyed, so a shared checkout
  corrupts both). Dependency order stays absolute: a wave dispatches only when every
  dependency of every PR in it is `done` — merged, never `in-review`.
- Start every task with `scripts/new_pr.sh NN slug`.
- LOC budget exceeded → stop and propose a split in the PR description. Budgets count the diff
  (src + tests + walkthroughs); they are honesty devices — undershoot freely, never trim to fit.
- The PR description contains: the acceptance checklist with results, files touched, Default
  decisions exercised, and a `DEVIATIONS` section (present even if empty).

## 2. Hard prohibitions
- Never modify `src/{{PACKAGE}}/contracts/` except on a `contract-change/` branch with the
  decider's explicit, logged approval (`docs/agents/ORCHESTRATOR.md`).
- Never add a dependency not in `plan/CONVENTIONS.md` §Dependencies or the task's own line.
- Never weaken or delete a failing test, broaden to `Any`, add `type: ignore`, or lower a
  threshold to get green. Two genuine fix attempts, then stop and write findings.
- No network in unit tests; downloads and services live behind `@pytest.mark.integration`.
- No `TODO`/`FIXME` — do it, or log it in your branch's decisions file
  (`docs/memory/decisions/<branch>.md`) keyed by PR.
- Never edit `scripts/hooks/`, `scripts/audit_pr.py`, `.github/workflows/` or `.claude/`
  inside a task PR. Tooling blocking you incorrectly → `QUESTION:` PR, never a bypass
  (`--no-verify` is a bypass). This binds **executors**. The decider may change agent
  definitions and skills that do not widen any authority, as its own reviewed `plan/` PR.
  Hooks, `scripts/audit_pr.py`, workflows, settings, this §2 and §4 are reserved for the human
  (team mode: the harness owner, `OWNERS.toml`): the decider prepares such a PR and files it
  in `docs/memory/HUMAN_INBOX.md`, never merges it.
- Never commit data files, credentials or tokens (`data/README.md`).

## 3. Determinism and style
- Global test seed 1337; randomness only through explicit Generator/Random parameters.
- `mypy --strict src/` zero errors; `ruff check` + `ruff format --check` clean.
- Timestamps timezone-aware UTC. Floats asserted with `pytest.approx` and an explicit tolerance.
- Error messages follow `plan/CONVENTIONS.md` §Errors — a review criterion, not decoration.

## 4. Stop and ask
Open a draft PR `QUESTION: <topic>` and wait when: two acceptance commands conflict; a
contract seems wrong for the task; a plan algorithm is clearly incorrect on the given test
data; a needed decision has no Default; or tooling blocks incorrectly. The decider
(`docs/agents/ORCHESTRATOR.md`) answers it; executors never answer their own.

## 5. Definition of Done (every PR)
```
[ ] TDD protocol followed (scripts/tdd status shows red → green → refactor history)
[ ] All task-file Acceptance commands pass locally (paste summary)
[ ] mypy --strict src/ → 0 ; ruff check . && ruff format --check . → clean
[ ] pytest -m "not integration" -q → pass ; coverage delta ≥ 0 (report both)
[ ] scripts/audit_pr.py → PASS (attach output)
[ ] docs/memory/handoff/<branch>.md written ; ROADMAP.md status column updated
[ ] DEVIATIONS present (even if empty) ; LOC within budget (report actual)
[ ] any surprise named in DEVIATIONS has a line in docs/memory/gotchas.md
```

## 6. TDD protocol (mechanized: scripts/tdd, scripts/hooks/*, scripts/audit_tdd.py)
Phase machine per branch via `scripts/tdd <phase>`; hooks enforce it at commit time.
```
red      only tests/ may change; pre-commit RUNS the changed tests and REJECTS the commit
         unless they FAIL. Message: "red(PR-NN): ...".
green    src/ + tests/ (test edits limited to imports/typos — the auditor checks for
         assertion weakening). Changed tests must PASS + selected fast suite PASS.
         Message: "green(PR-NN): ...".
refactor selected fast suite passes; changed or removed assert lines in tests/ are rejected
         (added ones are allowed in a tests-only commit). Message: "refactor(PR-NN): ...".
docs     only *.md / docs/** / plan/** (+ scripts/budgets.toml). Message: "docs(PR-NN): ...".
showcase walkthroughs/**, docs/capabilities.md, docs/status.md, docs/memory/**,
         plan/ROADMAP.md, plan/value/**, .claude/skills/showcase/** only; no tests run.
         Message: "showcase(PR-NN): ...". Phase-S PRs only (.claude/agents/showcaser.md).
spike    tmp/** and docs/bench/spikes/** only; no tests run. Message: "spike(SPIKE): ...".
         Research-track branches only (spike/<id>); never library code or tests.
```
**A refactor must not change a user-visible error message.** The hook rejects modified
`assert` lines because a refactor may not quietly weaken the spec; error text is the other
half of that spec and nothing mechanical guards it. If the text must change, that is a
red → green cycle, not a refactor.
"fast suite" is `pytest -m "not integration and not slow"`. `pre-push` and CI run
`-m "not integration"`, so `slow` tests still gate every merge.
The tag inside the parentheses is derived from the branch name: `pr-NN-slug` → `PR-NN` ·
`plan/<slug>` → `PLAN` · `spike/<id>` → `SPIKE` · `contract-change/<topic>` → `CC`. A branch
matching none of them cannot commit. `PLAN` and `SPIKE` own no task number, so `audit_pr.py`
reports `loc_budget` / `handoff_entry` / `acceptance_match` as skipped for them.
Every branch: ≥1 red before the first green (hook + CI `tdd-audit` enforce).
Mid-PR bug fix? Same protocol — failing test first.
Generated files (goldens, fixtures): committed in red when they ARE the test, in green when
they are outputs under test. "No testable surface" claims go to `docs` commits and will be
challenged by the auditor.
