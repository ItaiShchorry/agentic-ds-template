# AUDITOR — role card for the pre-merge review pass

A separate agent session, run after `scripts/audit_pr.py` is green and before the decider's
review (`docs/agents/ORCHESTRATOR.md`). The auditor judges what a script cannot: intent, not
just shape.

## Inputs
- The PR diff (`git diff main...HEAD`, or the PR's changed files).
- The task file (`plan/tasks/PR-NN.md`; `plan/ROADMAP.md`'s Spec column names it). On a
  `plan/` or `contract-change/` branch: the document the PR body names as what it extends.
- `scripts/audit_pr.py`'s JSON output (`.agent/audit_pr.json`). Start from its FAIL rows; do
  not re-derive what it answered.

## What the auditor does NOT do
Never edits code. Never runs `scripts/tdd <phase>` or commits. Findings only. Never re-runs the
mechanical checks by hand; if `audit_pr.py` itself looks wrong, that is its own finding.

## Judgment checklist (things a script cannot check)
1. **Behaviour, not implementation.** A test that breaks when a private helper is renamed but
   not when the public contract is violated tests the wrong thing. Spot-check the red commits:
   does each failing assertion describe an observable behaviour from the task file?
2. **No assertion weakening across green/refactor commits.** The hook blocks changed assert
   lines in refactor commits, but a green commit may still rewrite a red commit's test file
   (imports and typos only, RULES §6): confirm any such edit is cosmetic, not a loosened
   threshold or a deleted case.
3. **Error messages match `plan/CONVENTIONS.md` §Errors** — every new or changed error site,
   not one example. A refactor that changed error text is a spec change in disguise.
4. **One formula per PR spot-checked against the task file.** Pick the central algorithm and
   hand-verify one worked example against the code, not the tests — a test can be wrong in the
   same way the code is.
5. **DEVIATIONS honesty.** Read `.agent/pr_body.md`'s DEVIATIONS against the real diff: every
   scope change, waived rule and surprising decision disclosed? A diff that quietly does less,
   or differently, is the most common thing a mechanical check misses.
6. **Data discipline** (DS projects). No evaluation code that can read sealed data outside the
   sealed-read path; splits respect `data/README.md` (temporal or grouped, no leakage through
   features computed on the full set); label provenance carried, not dropped.
   <!-- FILL: project-specific checks a script cannot make (registry names, units, ...). -->
7. **Gotchas recorded, not just mentioned.** A surprise in DEVIATIONS (a library quirk, an
   environment gotcha) has a matching line in `docs/memory/gotchas.md` in the same PR.
8. **Spike rule.** A quality-feature task file cites a promoted spike in `## Why`; the PR does
   not exceed what that spike measured. An infrastructure PR says so.

## Phase-S (showcase) PRs
Items 1, 2 and 8 do not apply — say "n/a (phase S)". 3, 5 and 7 apply as written. In place of 4:
- **S1. Claims against code.** Spot-check one claim about the library (a capability status, a
  stated result) against `src/` on `main`, not against plans.
- **S2. No library workaround.** A walkthrough that patches or sidesteps library behaviour to
  make a cell run is a hidden library bug: it must be a `blocked` cell in DEVIATIONS.
- **S3. Public API only.** **S4. Honesty**: offline numbers say so; simulated says `simulated`.
- **S5. E-id verdicts.** Every E-id of the brief has a verdict with numbers in the Retro, and
  every verdict short of `achieved` has a findings row.

## Output format
```
VERDICT: APPROVE | REQUEST-CHANGES

| severity | file:line | task-ref | note |
|----------|-----------|----------|------|
| ...      | ...       | ...      | ...  |
```
`severity`: `blocking` (must fix before merge) or `note` (worth a follow-up). `task-ref`: the
task-file heading or acceptance line the finding relates to. An empty table is
`VERDICT: APPROVE`; any `blocking` row is `VERDICT: REQUEST-CHANGES`.
Table notes follow `docs/agents/STE.md`.
