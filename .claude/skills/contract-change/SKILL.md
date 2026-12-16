---
name: contract-change
description: Procedure for when src/<package>/contracts/ is genuinely wrong for the task — impact scan, contract-change/<topic> branch, CONTRACT-CHANGE PR template, migration note. Not a normal PR path.
---

# contract-change

Procedure for when `src/{{PACKAGE}}/contracts/` is genuinely wrong for the task at hand — not a
normal PR path (plan/RULES.md §2; see `src/{{PACKAGE}}/contracts/CLAUDE.md`).

## When this applies
Only when a normal pr-NN-slug branch cannot proceed without changing a frozen type, protocol
or error class — a missing field, a Literal that needs widening, a validator that is wrong. If
you can build the task without touching contracts/, do that instead.

## 1. Impact scan
Before writing anything, find every consumer of what you are about to change:
```
grep -rn "from {{PACKAGE}}.contracts" src/ tests/
grep -rn "<the specific name you are changing>" src/ tests/ plan/ docs/ walkthroughs/
```
Also check anything serialised with the old shape (saved configs, goldens, cached artefacts,
data written by earlier runs). List every hit in the PR body; each needs a matching change in
the same PR (never a follow-up "will fix call sites later").

## 2. Branch and protocol
`contract-change/<topic>` (not pr-NN-slug), created by hand — **set core.hooksPath yourself**
(`git config core.hooksPath "$(git rev-parse --show-prefix)scripts/hooks"`). Commit prefixes
become red(CC)/green(CC)/refactor(CC)/docs(CC); the phase machine is otherwise the same
(`.claude/skills/tdd-protocol/SKILL.md`). The decider's approval (`docs/agents/ORCHESTRATOR.md`),
logged in the decisions file and naming the impact scan, is required before merge. Team mode:
a code owner of contracts/ approves too (`.github/CODEOWNERS`).

## 3. CONTRACT-CHANGE PR template
```markdown
## CONTRACT-CHANGE: <what and why>

### What is wrong with the current contract
<the specific gap or error, with the task/PR that surfaced it>

### Impact scan
<every grep hit from step 1, with a checkbox per call site updated in this PR>

### Before / after
<the exact type/field/protocol diff — not a paraphrase>

### Migration
<how existing data, goldens, saved configs referencing the old shape are handled>

### DEVIATIONS
<present even if empty>
```

## 4. Migration note (mandatory)
Append one line to `docs/memory/decisions/<branch>.md` keyed by this change: what changed, why
the original contract was wrong, what it costs downstream. A contract-change PR without it is
incomplete, not just undocumented.

## See also
`.claude/skills/project-pr/SKILL.md` for the parts of the workflow this does not override
(acceptance checklist, DoD).
