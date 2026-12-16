# {{PROJECT_NAME}} — implementation plan

The reference plan. Task files under `plan/tasks/` supersede it for every PR they cover; the
milestone sections below are filled one milestone at a time by the design session
(`.claude/skills/milestone-design/SKILL.md`), never all at once up front.

## §0 How this plan is executed
- Plan-driven: every milestone becomes a value brief, then numbered PRs with task files,
  scheduled in parallel waves (`plan/SPLIT_GUIDE.md`, `plan/PARALLEL_GUIDE.md`).
- Two tracks: a research track (spikes on dev data, no TDD, methodologist review) decides what
  is worth building; a product track (TDD, audit, merge gates) builds it.
- Mechanically enforced: git hooks (`scripts/hooks/`), `scripts/audit_pr.py`, CI.
- Evidence-first: outcome bars are held-out numbers against named baselines; every result,
  hit or miss, becomes a findings-register row the next design must map.

## §1 Problem
<!-- FILL: the decision the library makes, the users, the data, why the obvious baseline is
not enough. Half a page. -->

## §2 Baselines and how we are judged
<!-- FILL: the named vanilla baselines (the simplest thing a competent team would ship), the
metric(s), the dev cells/slices and the sealed (held-out) windows. Who reads the sealed windows
(solo: the decider; team: the evaluation owner). -->

| baseline | what it is | why it is the bar |
|---|---|---|
| | | |

## §3 Lever prior for this field
<!-- FILL: rewrite CLAUDE.md §Lever ranking with sizes for this domain, citing evidence. -->

## §4 Architecture and contracts
<!-- FILL: the packages, the frozen contracts (src/{{PACKAGE}}/contracts/), the public API. -->

## §5 Harness (phase 0)
The template ships the harness already: hooks, audits, test selection, run jobs, autopilot,
role cards, skills, memory layout. Phase 0 of a new project is only:
1. `python scripts/init_template.py --name ... --package ... --install-hooks`.
2. Fill the `FILL:` slots (CLAUDE.md, CONVENTIONS, data/README.md, OWNERS.toml if a team).
3. Replace the example contract in `src/{{PACKAGE}}/contracts/` with the real seam (a reviewed
   PR; after it merges, contracts are frozen).

## §6 Milestones
One row per milestone; the detail lives in its value brief and execution plan.

| M | name | value brief | execution plan | status |
|---|---|---|---|---|
| M1 | <!-- FILL --> | plan/value/M1-value-brief.md | plan/execution/M1_execution_plan.md | design |

## §7 Open questions
<!-- FILL: what is not decided yet, and who decides it. -->
