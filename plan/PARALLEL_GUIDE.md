# PARALLEL_GUIDE — running independent PRs concurrently

`plan/SPLIT_GUIDE.md` governs task-file **generation**; this governs **execution**. Its input
is `plan/execution/M<N>_execution_plan.md`, produced by the same generation pass.

**Who decides.** The human delegates review, merge and day-to-day decisions to **the decider**
— the orchestrator session, `docs/agents/ORCHESTRATOR.md`. What the human keeps (paid spend,
credentials, repo settings, harness and gate files, strategy) is listed in that card and goes
to `docs/memory/HUMAN_INBOX.md`. In team mode each reserved item maps to a role in `OWNERS.toml`.

**What does not change.** Every PR still gets `scripts/audit_pr.py`, a fresh-session auditor
pass, the decider's review and a squash-merge — plus, when the auditor files findings, one fix
round between them. Workers implement, a fresh auditor judges, a fixer fixes, the decider
reviews and merges. If you find yourself merging off a wave report instead of reading the PRs,
the mode has failed.

## Where you run this
**Launch the orchestrator session from the project root** (the directory holding
`pyproject.toml`). `.claude/agents/*.md` resolves from the session's workspace root and
`~/.claude/agents/` only; a session started elsewhere sees no `coder`, `auditor`, `fixer`,
`showcaser` or `methodologist`, and every dispatch silently degrades to a hand-carried brief.
**Check that the agent types resolve before dispatching**, not after.

## The loop
1. **Pick a wave.** The lowest wave in the execution plan whose every dependency is `done` in
   `plan/ROADMAP.md` — **merged, never `in-review`**.
2. **Dispatch one `coder` per PR** (Sonnet), each in its own git worktree, with the execution
   plan's §Dispatch briefs line verbatim plus the worktree path. A phase-S PR gets `showcaser`.
3. **The worker runs the normal loop**: `scripts/new_pr.sh`, red → green → refactor,
   `audit_pr.py`, opens the PR.
4. **Dispatch a fresh `auditor` per PR** (strong model). It emits `docs/agents/AUDITOR.md`'s
   `VERDICT` block. Findings only; it has no Edit or Write tools.
5. **Dispatch a `fixer` per PR with findings** (Sonnet), in the **same worktree as the PR**,
   with the auditor's `VERDICT` block verbatim. **One round per PR per wave.**
6. **Wave report.** Per PR: the verdict, the auditor's table **unchanged** plus the fixer's
   disposition per row (resolved / declined-with-reason / escalated-open), DEVIATIONS, LOC
   actual vs budget. Written to `docs/memory/handoff/wave-<milestone>-<n>.md`.
7. **The decider decides each open row and merges each PR** behind
   `docs/agents/ORCHESTRATOR.md` §Merge gates, in the execution plan's merge order, rebasing the
   next PR after each merge. Every decision is an `ORCH` line in the decider's decisions file.
   A PR that fails a gate stays open and is named in the report; it does not block the wave.
8. **Close out** on a `plan/<slug>` branch: ROADMAP rows, wave handoff, `docs/status.md` line,
   and a `docs/memory/findings.md` row for every new diagnosis, unflipped knob or miss.
9. **Write `.agent/next_prompt.md`** (two lines: next action + governing document) and end the
   session. `scripts/autopilot.py` starts the next one fresh.

## Worker preamble — three correctness requirements
Each one fails silently if skipped. They live in `.claude/agents/coder.md` too.

**One worktree per worker.** `.agent/pr_body.md`, `.agent/audit_pr.json` and
`.agent/coverage-main.txt` are fixed, unkeyed paths; only `.agent/state/<branch>.json` is keyed.
Two workers in one checkout overwrite each other's PR body, and `acceptance_match` then compares
one PR's body against another PR's task file. A stale body from an earlier branch bites the
same way across time. Worktrees sit **beside the git toplevel, never inside it**:
```sh
ROOT=$(git rev-parse --show-toplevel)          # from anywhere inside the repo
PREFIX=$(git rev-parse --show-prefix)          # empty unless the project is nested
WT=$(dirname "$ROOT")/$(basename "$ROOT")-pr12 # beside the toplevel, never inside it
git worktree add --detach "$WT" main           # detached: new_pr.sh creates the branch
cd "$WT/$PREFIX" && sh scripts/new_pr.sh 12 feature-slug
```
A `contract-change/` branch cannot use `new_pr.sh`: create it by hand **and set
`core.hooksPath` yourself**.

**Hooks preflight.** `git config core.hooksPath` must resolve to an existing directory before
any work. git treats a *missing* hook as success: an unset path means every commit passes
unenforced, silently.

**A venv only when the PR changes dependencies.** The hooks bind `$ROOT/src` on `PYTHONPATH`
(`scripts/hooks/_python.sh`) and refuse a foreign package, so source isolation is automatic.
Installed distributions are not: a PR that adds or removes a package needs its own environment.

## Fix round — what a fixer may resolve, and what it must not
The auditor judges; the fix round acts. **A fixer may resolve** what the task file already
settles and the diff failed to match: a missing gotchas line, an undisclosed scope change, a
factual error in the PR body, a formula that does not match the worked example, a test
asserting an internal detail. **It may decline** a real finding that no phase fixes cleanly,
with the reason logged. **It must escalate** (row stays open for the decider): anything RULES
§1 makes the decider's call (an LOC split first); anything needing a task-file edit; anything
needing a `contracts/` change; anything whose only fix the phase machine forbids; anything that
needs a hook bypassed. Anything that fits no list is escalated by default.

**The phase follows what the fix touches.** Logic (`src/`, `tests/`) → full TDD, red included.
Only `*.md` → one `docs` commit. Neither may smuggle the other.

**Re-audit, bounded.** A markdown-only round gets no re-audit. A round that touched `src/`,
`tests/` or walkthrough code gets **one**, by resuming the same auditor (it holds the context)
or, if that fails, a fresh auditor on the full diff. There is no third pass: whatever is still
open goes to the decider with both rounds attached.

## Next-step prompt — how a wave hands off
The last thing a wave does is overwrite `.agent/next_prompt.md` — one or two lines naming the
next action and the document that governs it. Only the orchestrator writes it.
```
Orchestrate M2 wave 3 (PR-14, PR-16) per plan/PARALLEL_GUIDE.md and
plan/execution/M2_execution_plan.md.
```
Other first lines: `STOP <reason>` (only for reserved items, once nothing unblocked remains) and
`WAIT-RUNS` (only running jobs remain; the lines after it are the prompt for after a change).
If two lines will not hold it, something is missing from the documents the next session
already reads — put it there. **Never carry an open finding forward silently**: a deferred row
becomes a task file, a findings row or an inbox entry, never a prompt line.

**Fresh context per wave — `scripts/autopilot.py`.** It runs headless sessions back to back
(`claude -p`), each with a STATE SWEEP (open PRs, dirty worktrees, run jobs) before the prompt.
An unfinished wave is resumed; a STOP gets one re-fire; usage limits are waited out and the same
session resumed; it ends only on no progress, expired auth or a positive `--max-sessions`. See
its module docstring for every flag. **A headless session waits for its whole wave**: dispatch
each round as parallel foreground Agent calls (`run_in_background: false`), never end a turn
with an agent unreported, and name every PR left open on a line starting `#<n>` with its reason.

## Orchestrator rules — the decider's discipline
- Merges only behind the gates; no waivers to unblock a wave.
- Never implements and never audits its own work; never edits the auditor's table.
- Spec fixes go through a `plan/<slug>` branch, never into a worker's branch.
- Answers `QUESTION:` PRs in its own session, logs the answer, re-dispatches.
- Logs every decision as `ORCH`; reserved items go to the inbox and work moves on.

## Choosing a concurrency cap
The cap is **review throughput**, not the DAG width: a wave wider than you can read gets
rubber-stamped. Before the first concurrent wave, measure what the inner loop costs with
several workers' hooks running at once (`scripts/suite_lock.py` serialises them).

## When it goes wrong
- A worker is blocked → it opened a `QUESTION:` PR. The decider answers; do not answer inside it.
- Two workers conflict on a file → the collision map missed it: fix `## Touches`, regenerate.
- A dependency turns out wrong → stop the wave; `plan/ROADMAP.md` is the source of truth.
- A PR fails review → back to a work session; the rest of the wave is unaffected.
