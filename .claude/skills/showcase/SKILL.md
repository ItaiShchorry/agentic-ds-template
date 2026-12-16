---
name: showcase
description: The milestone showcase task, the last PR of every milestone (phase S) — walkthroughs and the capability map made true for what shipped, then a real-mode verdict per E-id appended to the value brief's Retro, every miss filed as a findings row. Not TDD.
---

# showcase

The last PR of every milestone. It makes the walkthroughs and `docs/capabilities.md` true for
everything the milestone delivered, then closes with a real-mode value verdict per E-id. It is
**not TDD** (no red/green, no tests). Individual library PRs never do this work.

## Setup
1. Branch `pr-NN-showcase-m<n>` (ROADMAP phase `S`), built by `.claude/agents/showcaser.md` in
   its own worktree, started with `sh scripts/new_pr.sh NN showcase-m<n>`.
2. `scripts/tdd showcase` — hook-enforced scope; commits are `showcase(PR-NN): ...`.
3. Read: the milestone's value brief, the merged task files and handoffs of its PRs,
   `walkthroughs/README.md`, `docs/capabilities.md`, the findings rows the brief mapped.

## Checklist
1. **Triage.** What changed on `main` since the last showcase (`git log <last-showcase>..main`),
   and which walkthroughs and capabilities it touches.
2. **Repair API drift** in walkthroughs. A library bug is never fixed or worked around here:
   mark the cell `blocked` with a one-line description and the branch/issue link, and list it
   under DEVIATIONS. The decider turns it into a library task.
3. **Update `docs/capabilities.md`.** New ids never reuse old ones. Status comes from code on
   `main`, never from plans. Refresh `docs/status.md` (the human's one page) to match.
4. **Update walkthroughs** (`walkthroughs/`, from `walkthroughs/_TEMPLATE.py` once it exists).
   Cite capability ids in the cells that show them.
5. **Offline green.** The walkthrough runner the task file names exits 0 in offline mode. No
   other tests run. Shipped capability ids that no cell cites: cite them, or say why not.
6. **Close-out (run by the decider; real mode).** Real mode on free/local resources costs
   nothing and the decider runs it; anything needing paid spend goes to the inbox. Then a
   verdict for each E-id of the brief: `achieved` / `partial` / `not achieved` /
   `not measurable yet`, each with numbers and the report it comes from. A pass on presence
   only is `partial`. Put the table in the PR body and append it to the brief's §6 Retro.
   `not achieved` never blocks the milestone — it feeds the next brief.
7. **Findings.** Every verdict short of `achieved` becomes or updates a row in
   `docs/memory/findings.md`. A failed bar stays `open` until a later E-id re-tests it or a
   ruling retires it. The Retro lists every opt-in knob still unflipped, each with the exit
   that rules on it.
8. **Wrap-up.** Handoff file, ROADMAP status, PR.

## Rules
- Honesty: offline / synthetic mode shows mechanisms, not quality, and any cell with headline
  metrics there says so; simulated components say `simulated`; an argument that only holds on
  synthetic data is a wrong argument.
- The `showcase` scope is hook-enforced: walkthroughs, `docs/capabilities.md`,
  `docs/status.md`, `docs/memory/`, `plan/ROADMAP.md`, `plan/value/`, and this skill. Needing
  anything else is a stop-and-ask (RULES §4), never a route around the hook.
- Public library API only: no `_private` names, no monkeypatching internals.
- **This step decays if nobody checks it.** If the walkthroughs did not run in real mode, the
  Retro says so in one line — never a verdict copied from a plan.
- Team mode: the showcase demo is a team ritual; the value gate is signed by the named owner.
