# M<n> value brief — <milestone name>

Copy to `plan/value/M<n>-value-brief.md` at the start of the milestone design session
(process: `.claude/skills/milestone-design/SKILL.md`). The brief is a commitment the showcase
checks: every E-id gets a verdict in §6.

## 0. Inputs
- The human's stated goals this milestone serves (quote them; each E-id names the one it serves):
- The previous milestone's Retro and learnings review (`plan/value/M<n-1>-learnings-review.md`):
- Strategy stop rule count (consecutive milestones without an attributable held-out gain): <k>
  <!-- 2 or more: no design work until the human (team: the area owner) rules. -->
- **Findings register mapping** — every `open` or `unowned` row of `docs/memory/findings.md`:

| finding id | mapped to (E-id or PR) | or retired by (ruling link) |
|---|---|---|
| | | |

## 1. Expected improvement
Our own evidence first (error reading, stage headroom, what a free agent did that the library
cannot); literature chooses how, not what. One row per improvement.

| E-id | Improvement | Lever (rank) | Outcome bar: held-out metric vs named baseline | Expected size | Evidence (spike / finding) |
|------|-------------|--------------|-----------------------------------------------|---------------|-----------------------------|
| E1   |             |              |                                               |               |                             |

Exit bars are outcomes only (three to five). Presence ("built", "tested") goes in task files.
Not measurable yet: <improvements we expect but cannot measure, and why>

## 2. Is this the best we can do here?
Every source cited with a link and its takeaway; then the alternatives, judged. Uncited
research did not happen.

| Source (link) | Takeaway |
|---------------|----------|
|               |          |

Alternatives considered: <option — verdict>

## 3. Value-maximizing additions
| Change (add / swap / cut) | Expected effect | Rough cost | Needs a spike first? |
|---------------------------|-----------------|------------|----------------------|
|                           |                 |            |                      |

Spikes to run before the product PRs (research track): <S1: question, cells, MDE> ...

## 4. Decision
- Adopted scope:
- E-ids the showcase checks:
- Rejected additions, with reasons:
- Logged as: `ORCH <date> M<n> design: ...` in `docs/memory/decisions/<branch>.md`

## 5. Impact on later milestones
Proposed edits to `plan/ROADMAP.md` and `IMPLEMENTATION_PLAN.md` §Milestones:

## 6. Retro
Appended by the showcase task at close-out. Verdicts: achieved / partial / not achieved /
not measurable yet — each with numbers. A pass on presence only is `partial`.

| E-id | Verdict | Evidence (numbers, report link) | Findings row |
|------|---------|----------------------------------|--------------|
|      |         |                                  |              |

Opt-in knobs still unflipped (each with the exit that rules on it):
Every verdict short of `achieved` becomes or updates a row in `docs/memory/findings.md`.
