---
name: project-pr
description: Start-to-finish workflow for one PR (pr-NN-slug branch) in this repo, with the Definition of Done verbatim. Use when starting, continuing or closing out a task file under plan/tasks/.
---

# project-pr

End-to-end workflow for one PR (plan/RULES.md, plan/CONVENTIONS.md). Use this whenever
starting, continuing, or closing out a pr-NN-slug branch.

## Workflow
1. **Read the spec.** `plan/tasks/PR-NN.md` (plan/ROADMAP.md's Spec column links it). Also
   reread plan/RULES.md and plan/CONVENTIONS.md — they bind on every PR. Read the task file's
   `## Why`: a quality feature cites a promoted spike; do not build beyond what it measured.
2. **Start the branch.** `scripts/new_pr.sh NN slug` — creates pr-NN-slug, points
   core.hooksPath at scripts/hooks, resets phase state. A PR that implements no numbered task
   (plan expansion, task-file generation) uses `scripts/new_pr.sh plan <slug>`; a research
   report uses `scripts/new_pr.sh spike <id>`. Never borrow a pr-NN a real task file needs.
3. **Acceptance checklist into the PR body** (`.agent/pr_body.md`). Before writing code, copy
   the task file's `## Acceptance` block byte-for-byte, so the checklist exists before you start.
4. **scripts/tdd red** → write only the failing tests for the next slice of behaviour. Commit
   "red(PR-NN): ...". If you cannot state the failing test, reread the task file, then ask
   (draft PR "QUESTION: <topic>") rather than guess.
5. **scripts/tdd green** → the smallest src/ change that makes those tests (and the selected
   fast suite) pass. Commit "green(PR-NN): ...".
6. **scripts/tdd refactor** (optional per slice) → clean up with the suite green and no staged
   assertion changes. Commit "refactor(PR-NN): ...".
7. Repeat 4-6 per behaviour slice until the task file's deliverables are done.
8. **scripts/tdd docs** → write `docs/memory/handoff/<branch>.md` (template in
   docs/memory/HANDOFF.md), log Default decisions in `docs/memory/decisions/<branch>.md`, add a
   gotchas line for any surprise, update `plan/ROADMAP.md`'s status column. Commit
   "docs(PR-NN): ...".
9. **Self-audit before requesting review**: run every command in the Acceptance block plus
   `python scripts/audit_pr.py`; paste real output into the PR body, not a paraphrase.
10. Fill in DEVIATIONS (present even if empty) and open the PR (`gh pr create`).

## Definition of Done (verbatim, plan/RULES.md §5)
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

## PR body skeleton
```markdown
Task: plan/tasks/PR-NN.md
## Acceptance
<the task file's block, byte-for-byte, then results under it>
## Files touched
## Default decisions exercised
## DEVIATIONS
<present even if empty: every scope change, waived rule, surprise>
## audit_pr.py
<pasted output>
```

## When to stop and ask
Open a draft PR "QUESTION: <topic>" and wait when: two acceptance commands conflict; a
contract seems wrong for the task; a plan algorithm is clearly incorrect on the given test data;
a needed decision has no listed Default; or tooling blocks you incorrectly (never bypass with
--no-verify — a hard prohibition, plan/RULES.md §2). A push whose head is a `red(...)` commit
skips the pre-push suite, so the QUESTION PR can carry its failing tests.

## See also
`.claude/skills/tdd-protocol/SKILL.md` for the phase machine mechanics;
`.claude/skills/contract-change/SKILL.md` if the task needs a contract change mid-flight.
