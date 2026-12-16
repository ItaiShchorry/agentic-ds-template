# SPLIT_GUIDE — generating task files for a milestone

Task-file generation is itself a reviewed PR (`plan/<slug>` branch, tag `PLAN`), done by the
decider with a strong model after the milestone's value brief is decided
(`.claude/skills/milestone-design/SKILL.md`). The template below is the standing contract for
every batch. The template file is `plan/tasks/TEMPLATE.md`.

## Template (mandatory sections, in order)
1. Header: phase, depends-on, LOC budget, track (`product` or `product (infrastructure)`).
2. **Why** — the evidence: `Spike: docs/bench/spikes/<file>.md → promote` for a quality
   feature, or `Track: product (infrastructure)` / `(correctness)`. Plus
   `Build vs adopt: <candidates, with links> → <adopt X | build, because ...>`.
3. **Read before starting** — exact file list; total bundle ≤ ~1,200 lines. Always
   `plan/RULES.md` + this task file; add `plan/CONVENTIONS.md` only when its tables are used;
   list the specific src/tests files the task builds on. NEVER "read the plan".
4. Goal (≤ 3 sentences). 5. Deliverables (files + exact signatures).
6. **Touches** — a machine-readable footprint (`create:` / `modify:` / `test:`, paths
   separated by ` · `, `—` for none), so the collision map in the execution plan is computed,
   not eyeballed. Deliverables only — omit the universal wrap-up (ROADMAP row, handoff file,
   decisions file), which per-branch files made conflict-free.
7. **Tests first (red)** — enumerated test function names with a behaviour table
   (given / when / then), written so the red commits can be made from it alone.
8. Implementation notes (green). 9. **Worked example** where the task is algorithmic.
10. Traps. 11. Out of scope. 12. Default decisions. 13. **Acceptance** (verbatim commands).
14. Wrap-up (ROADMAP + handoff).

## Non-negotiable generation rules
- **Truth migration:** merged contracts are referenced by path (`src/{{PACKAGE}}/contracts/...`),
  never restated. Algorithms not yet in code ARE restated normatively, with verbatim constants.
- Acceptance blocks must be copyable verbatim into the PR body (`audit_pr.py` checks byte
  equality of the `## Acceptance` section).
- Worked examples: every algorithmic task names one, hand-computed, before any code exists.
- Test-name enumeration is mandatory; "add tests for X" is not a spec.
- After generating, update the ROADMAP Spec column and `scripts/budgets.toml` (same commit).
- **Every generation pass also produces `plan/execution/M<N>_execution_plan.md`** (template
  `plan/execution/TEMPLATE_execution_plan.md`) — the dependency DAG, the waves and the
  collision map computed from the `## Touches` sections just written.

## Milestone-level rules for a plan-expansion PR
- **Value brief first.** `plan/value/M<n>-value-brief.md` (template `plan/value/TEMPLATE.md`):
  expected improvements with E-ids, cited research, additions, decision, and every open row of
  `docs/memory/findings.md` mapped. A plan-expansion PR without one is incomplete.
- **Spike first for quality features.** A task file for a quality feature cites its spike
  report in `## Why` (`Spike: docs/bench/spikes/<file>.md → promote`); the report is committed
  and meets `docs/bench/spikes/VALIDITY_CHECKLIST.md`. An infrastructure or correctness task
  file says `Track: product (infrastructure)` instead. `python scripts/audit_pr.py
  --spike-cited` checks this mechanically (opt-in; the maintainer decides whether it is on).
- **Outcome bars only.** Three to five milestone exit bars, each a held-out number against a
  named baseline. Presence ("built", "test-pinned") belongs in task-file acceptance.
- **Every milestone ends with a showcase task** (ROADMAP phase `S`, built by
  `.claude/agents/showcaser.md` with `.claude/skills/showcase/SKILL.md`), which grades each
  E-id and files every miss as a findings row. Individual PRs carry no walkthrough duties.

## Review checklist for generated task files (the decider, plus an independent auditor pass)
[ ] Reading bundle ≤ ~1,200 lines and sufficient — nothing needed is unlisted
[ ] No restated contracts; constants copied exactly (spot-check 3)
[ ] Red-section test tables executable as written  [ ] Worked example arithmetic checked
[ ] Every task file has `## Touches` and `## Why`  [ ] Execution plan waves and collisions match
[ ] Every quality-feature task cites a promoted spike; every other one declares its track
