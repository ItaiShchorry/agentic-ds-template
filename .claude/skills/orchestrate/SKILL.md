---
name: orchestrate
description: The decider's per-session checklist — one wave (or one design session) per session; dispatch, audit, fix, merge behind the gates, methodologist passes, findings, strategy stop rule, hand off to a fresh session.
---

# orchestrate

One orchestrator session = one wave (or one design session, or one spike close-out). The
decider's role card is `docs/agents/ORCHESTRATOR.md`; the loop is `plan/PARALLEL_GUIDE.md`.

## Start
1. Read `.agent/next_prompt.md` (missing → the lowest unfinished wave of the newest
   `plan/execution/` plan whose dependencies are `done`), `docs/memory/gotchas.md`,
   `docs/memory/HUMAN_INBOX.md`, the latest wave handoff under `docs/memory/handoff/`, and the
   `open` rows of `docs/memory/findings.md`. Team mode: also `rulings/` (merged rulings only)
   and your milestone's claim under `plan/claims/`.
2. `git pull --ff-only` on `main`; `gh pr list` — finish any PR the last session left open.
   `python scripts/run_jobs.py list` — act on `CHANGED` or `STALE` jobs.
3. Confirm `coder`, `showcaser`, `auditor`, `fixer`, `methodologist` resolve as agent types
   (PARALLEL_GUIDE §Where you run this).

## Run the wave
4. Dispatch one worker per PR (execution plan §Dispatch briefs), in parallel, each in its own
   worktree, naming the worktree path in the brief.
5. Per opened PR: a fresh `auditor`; with findings, a `fixer` in the same worktree; when the fix
   touched `src/`/`tests/`/walkthrough code, the re-audit **resumes the same auditor**. Keep
   every auditor's and fixer's id until its PR merges.
6. A worker's `QUESTION:` PR: answer it as the decider (task-file fix on a `plan/` branch, or a
   PR comment), log it, re-dispatch.
7. **Runs are jobs.** Start long runs with `python scripts/run_jobs.py start ...` and end the
   step; never watch one in the session. A wave never waits on a run. A greedy milestone run
   starts at its due time and runs alone (`--hold-suites`).
8. **Methodologist pass.** Before each spike job or milestone run is launched, and before each
   verdict enters `docs/memory/findings.md`, dispatch a fresh `methodologist`. No launch without
   `launch`; no register entry without `accept` (a `regrade:<status>` enters as regraded). Paste
   its `METHOD-VERDICT` block in the spike report or the run's notes.

## Decide and merge
9. Per PR, in merge order: decide every open row, check §Merge gates
   (`docs/agents/ORCHESTRATOR.md`), then `gh pr merge <n> --squash --delete-branch`; rebase the
   next PR of the wave onto `main`.
10. Log each decision and merge as `ORCH` in your decisions file; reserved items go to
    `docs/memory/HUMAN_INBOX.md` with a recommendation (team: an issue for the owning role).

## Close the session
11. On a `plan/<slug>` branch and PR (the commit-msg hook refuses `main`), audited like any plan
    PR, one `docs(PLAN)` commit:
    - ROADMAP rows `done`; the wave report as `docs/memory/handoff/wave-<m>-<n>.md` (the
      auditor tables verbatim, the fixer dispositions, each PR's agent tokens if known);
    - `docs/status.md`: a wave adds one "in progress" line (what merged, the targeted run that
      shows its value); a milestone exit refreshes the page;
    - `docs/memory/findings.md`: a row for every new diagnosis cause, every opt-in knob waiting
      for a default flip, every insight lever with a large effect and a tight CI, every spike
      verdict, every miss. Schedule each one or log why not. Update every row the wave touched.
12. A milestone's exit merged → its showcase PR is next; the showcase merged → the learnings
    review (`.claude/skills/learnings-review/SKILL.md`), then the next design session
    (`.claude/skills/milestone-design/SKILL.md`).
13. **Strategy stop rule, before any design session.** Count the consecutive closed milestones,
    newest first, with no held-out gain attributable to that milestone's work (no sealed cell
    where the library's margin over the best baseline rose by more than its CI against the
    milestone before). Read it from `docs/memory/findings.md` and each brief's §6 Retro.
    **Two or more** → an inbox entry (the count, the milestones, the evidence) and no design
    work until the human rules (team: the area owner). Other unblocked work continues.
14. Write `.agent/next_prompt.md` (two lines), `WAIT-RUNS` + prompt when only running jobs
    remain, or `STOP` plus the reason when only reserved items remain. Then end the session —
    `scripts/autopilot.py` starts the next one fresh.

## Headless (autopilot) sessions
A `claude -p` session has no human to notice a half-done wave, so:
- **Dispatch foreground, in parallel, with `run_in_background: false` set explicitly** on every
  Agent call. Each round (workers, then auditors, then fixers) is one message with one call per
  PR; the message returns when every one has reported.
- **A resume is a dispatch too.** A re-audit or fixer follow-up counts as unreported until its
  VERDICT or disposition returns. Never end the session while one is outstanding.
- **A report that says "waiting", or names a commit still running, is not a report.** Check the
  branch; if the work is not there, re-dispatch with "your previous run ended before its commit
  finished". Before re-dispatching into a worktree, check it is quiet (no live git/hook/pytest
  process, no index lock).
- **Name every PR left open** on a line of the next prompt **starting** with `#<n>` and its
  reason — wave PRs, your close-out PR, QUESTION drafts, PRs prepared for the human. Autopilot
  stops with `unfinished-wave` on any PR this session opened that is open and unnamed.

## Rules
- Never implement, never audit your own work, never waive a gate, never edit the auditor's table.
- Prefer progress over waiting: a blocked PR stays open and the rest of the wave proceeds.
- Spend nothing that is reserved: paid spend is the human's (team: the budget owner).
- **Build or adopt.** Any task file you write or amend that specifies a non-trivial build first
  gets an online search for existing libraries, recorded as `Build vs adopt: ...` in `## Why`.
- **Spike rule.** A quality feature you want to add mid-milestone becomes a spike first, never a
  task file directly.
- **Sealed reads** (solo): once per gate, logged in `docs/bench/sealed_reads.md`, never
  optimised against; a re-read only when the first produced no number.
