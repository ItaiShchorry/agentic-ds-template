# M<n> (<name>) — execution plan

How M<n>'s PRs and runs may proceed concurrently. The reasoning is in
`plan/value/M<n>-value-brief.md`; the loop that consumes this file is `plan/PARALLEL_GUIDE.md`.
If this file and `plan/ROADMAP.md` disagree, ROADMAP is right.

M<n> has **two tracks**. The **product track** is the PRs below: TDD, audit, the merge gates.
The **research track** is §Spikes and runs: decider-run scratch scripts under `tmp/M<n>/`,
reports under `docs/bench/spikes/`, no TDD, a methodologist pass before launch and before each
verdict. Nothing from the research track enters the library except through a promoted spike's
task file, added by the mid-milestone pass.

## Dependency DAG
| PR | depends on | blocks |
|----|-----------|--------|
| | | |

## Waves
A wave dispatches only when **every** dependency of every PR in it is `done` in ROADMAP.

| PR | wave | slug | LOC | E-ids |
|----|------|------|-----|-------|
| | | | | |

**Why these boundaries.** <File footprint and dependency, so waves are as wide as review allows.>

## Collision map
Computed from each task file's `## Touches`. Two PRs in one wave may not share a `modify:` path.

| path | PRs touching it | resolution (different waves / merge order) |
|------|-----------------|--------------------------------------------|
| | | |

## Merge order
Within each wave, the order the decider merges in (rebase the next PR after each merge).

## Spikes and runs
| id | question | cells (deciding? MDE80) | kind (`spike`/`milestone`) | due when | methodologist |
|----|----------|--------------------------|----------------------------|----------|---------------|
| S1 | | | spike | | before launch / on verdict |

Runs are detached jobs (`scripts/run_jobs.py start`); a wave never waits on a run. Runs share
caches: no run repeats work an earlier run did; a variant runs only the changed side. A cap is
sized from history (prior wall × 1.5). Sealed reads: once, at the milestone gate only.

## Critical path
## Concurrency cap
<Review throughput, not DAG width: how many PRs per wave the decider can actually read.>

## Dispatch briefs
Each coder gets "Execute plan/tasks/PR-<n>.md" plus its line below **and its own worktree path**.
- **<n>:** <the one trap or constraint this worker must not miss>

## Human checkpoints
Reserved items this milestone will need (spend, credentials, harness PRs, gate rulings), and when.
