---
name: milestone-design
description: The value-first design session that opens every milestone — value brief with E-ids from our own evidence, cited research, findings-register mapping, spikes before product PRs, then wave-schedulable task files. Run by the decider, never an executor.
---

# milestone-design

The value-first design session that opens every milestone. Run by the decider
(`docs/agents/ORCHESTRATOR.md`, a strong model) on a `plan/<slug>` branch; never an executor.
The output is a value brief, then wave-schedulable PRs. It writes plans and briefs only; it
never writes library code.

## Steps, in order
0. **Strategy stop rule first** (`.claude/skills/orchestrate/SKILL.md` step 13). Two or more
   milestones without an attributable held-out gain → stop and file it for the human.
1. **Read the evidence.** The previous brief's §6 Retro and its learnings review
   (`plan/value/M<n-1>-learnings-review.md`), `docs/status.md`, the "Not yet" section of
   `docs/capabilities.md`, the latest bench reports and sealed reads, accepted scout picks, and
   **`docs/memory/findings.md`**: every `open` or `unowned` row is mapped in the new brief to an
   E-id or a PR, or retired by a logged ruling. A brief that leaves a row unmapped is incomplete.
2. **Value brief §1: expected improvement.** Start from `plan/value/TEMPLATE.md`, saved as
   `plan/value/M<n>-value-brief.md`. Start from the human's stated goals before proposing any;
   say which goal each E-id serves. Each E-id: a stable id, the lever (CLAUDE.md §Lever
   ranking), the held-out metric and named baseline that measure it, an expected size. List
   what is not measurable yet.
3. **Design from our own evidence first (§2):** error reading, stage headroom, what a free
   agent did that the library cannot. Literature chooses *how*, not *what*: then web search
   and fetch, every source with a link and a one-line takeaway, alternatives named and judged.
   Answer "is this the best we can do here?" honestly. Uncited research did not happen.
4. **Value-maximizing additions (§3).** Add / swap / cut, each with expected effect and rough
   cost. Prefer orchestrating existing libraries over writing new components.
5. **Spikes before product PRs.** Every quality feature in scope gets a spike (research track,
   `docs/bench/spikes/TEMPLATE.md`) unless a committed spike already ended in `promote`. Name
   the spikes, their deciding cells and MDEs, and when the mid-milestone pass reads them.
6. **Decision (§4)**, logged as `ORCH` in your decisions file: adopted scope, the E-ids the
   showcase will check, rejected additions with reasons.
7. **Ripple (§5).** Edit `plan/ROADMAP.md` and `IMPLEMENTATION_PLAN.md` §6 for later milestones.
8. **Only now, plan expansion** — **numbered PRs**, per `plan/SPLIT_GUIDE.md`:
   - each PR has `plan/tasks/PR-NN.md` (from `plan/tasks/TEMPLATE.md`) with `## Why` and
     `## Touches`; each has a ROADMAP row and a `scripts/budgets.toml` row;
   - one `plan/execution/M<n>_execution_plan.md` (from its TEMPLATE): DAG, waves, collision
     map, merge order, spikes and runs, dispatch briefs;
   - PR boundaries drawn by file footprint and dependency, so waves are as wide as review allows;
   - infrastructure first where the spikes need it; promoted-spike PRs land at the
     mid-milestone pass (a `plan/` PR after the spike verdicts);
   - the breakdown ends with the `showcase-M<n>` PR (phase `S`), whose acceptance lists the
     brief's E-ids (`.claude/skills/showcase/SKILL.md`).
   A single-branch task list is not an acceptable output.
9. **Runs share caches.** No run repeats work an earlier run did; a variant runs only the
   changed side on the same cache against the earlier row; caps sized from history (× 1.5).
10. **Independent audit** of the plan PR by a fresh `auditor`, then merge (decider).

## Rules
- **The spike rule.** A quality feature enters a plan only with a committed spike report under
  `docs/bench/spikes/` that meets `VALIDITY_CHECKLIST.md` and ends in `promote`; its task file
  cites it in `## Why`. Infrastructure and correctness PRs are exempt and say
  `Track: product (infrastructure)`. A design question that needs a number gets a spike, not a PR.
- **Exit bars are outcomes only:** three to five per milestone, each a held-out number against
  a named baseline. Presence ("built", "test-pinned", "reported") goes in task-file acceptance.
- **Build or adopt.** Before a task file specifies a non-trivial build, search for existing
  libraries and published solutions; record `Build vs adopt: <candidates, links> → <call>`.
- The brief is a commitment the showcase checks; a plan-expansion PR without a brief is incomplete.
- Team mode: the design review walks every open findings row with its owner; the milestone DRI
  signs the decision; each spike and PR gets an owner (`plan/claims/`).
