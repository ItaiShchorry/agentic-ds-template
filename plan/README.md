# plan/ — how implementation runs

Precedence: `plan/tasks/PR-NN.md` > `plan/RULES.md` > `CLAUDE.md` > agent judgment. Conflicts
between any two → stop and ask (RULES §4).

| File | What it is | Who writes it |
|---|---|---|
| `RULES.md` | executor rules, DoD, the TDD phase table | human (reserved §2, §4) |
| `CONVENTIONS.md` | tooling, dependencies, errors, public API | decider, on a `plan/` branch |
| `ROADMAP.md` | one row per PR: depends, LOC, spec, status | design session; every PR updates status |
| `SPLIT_GUIDE.md` | how a milestone becomes task files | decider |
| `PARALLEL_GUIDE.md` | the wave loop | decider |
| `tasks/PR-NN.md` | one task file per PR (template `tasks/TEMPLATE.md`) | design session |
| `value/M<n>-value-brief.md` | the milestone's E-ids, research, decision, Retro | design session; showcase appends Retro |
| `value/M<n>-learnings-review.md` | end-of-milestone review (template) | a fresh read-only reviewer |
| `execution/M<n>_execution_plan.md` | DAG, waves, collision map, dispatch briefs | design session |
| `claims/` | team mode: milestone leases and PR-number ranges | each milestone's decider |

**Per-PR loop.** Decider dispatches a coder → coder builds under TDD and opens the PR → fresh
auditor → (fixer, one round) → decider reviews and merges behind the gates. A wrong spec is a
plan bug: fix the task file on a `plan/` branch, never the code to match a wrong spec.

**Phase boundaries.** A milestone opens with a design session
(`.claude/skills/milestone-design/SKILL.md`) and closes with a showcase PR, then a learnings
review (`.claude/skills/learnings-review/SKILL.md`). Two consecutive milestones without an
attributable held-out gain trigger a strategy review with the human before the next design
(the strategy stop rule, `.claude/skills/orchestrate/SKILL.md`).
