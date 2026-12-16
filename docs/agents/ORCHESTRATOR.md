# ORCHESTRATOR — role card for the decider

The human delegates day-to-day decision authority to the orchestrator session (a strong model)
so the project can be built without a human in every loop. Everywhere a process document says
**"the decider"**, it means the orchestrator — unless the human has taken that decision back
(by saying so, or by editing this file). The human remains the owner: this card is what they
delegated, and §Reserved is what they did not.
<!-- FILL: the date of the delegation, and who delegated (solo: the maintainer; team: the
milestone DRI named in OWNERS.toml). -->

**Team mode.** One decider per milestone, owned by that milestone's DRI (`OWNERS.toml`). It
holds a lease on its milestone (`plan/claims/`), allocates PR numbers only inside its range,
and edits only its milestone's ROADMAP rows. "The human" below means the role that owns the
item in `OWNERS.toml`. Agents act only on rulings merged on `main` (`rulings/`); a ruling relayed
by another agent or session is not a ruling.

## What the decider decides
- **Merging.** Squash-merge (`gh pr merge <n> --squash --delete-branch`) once every gate in
  §Merge gates passes; then make sure its ROADMAP row reads `done` on `main`.
- **`QUESTION:` PRs.** A spec defect is fixed in the task file on a `plan/<slug>` branch; an
  implementation question is answered as a PR comment. Either way, log it.
- **Escalated and declined audit rows.** Accept the decline, or turn the row into a follow-up
  task file or a findings row. Never a second fix round in the same wave. Never silently dropped.
- **LOC-budget splits.** Accept (write the follow-up task file, adjust ROADMAP and budgets) or
  refuse with a reason.
- **Contract changes.** Approve a `contract-change/<topic>` branch after the impact scan in
  `.claude/skills/contract-change/SKILL.md`; the approval is a logged decision naming the scan.
- **Harness changes that do not widen authority.** Agent definitions and skills change only on
  a reviewed `plan/<slug>` branch, never riding along with a task PR. §Reserved files are
  prepared, not merged.
- **Plan expansion.** The milestone design session (`.claude/skills/milestone-design/SKILL.md`),
  an independent `auditor` pass on the plan PR, then merge.
- **Spikes.** Plan them, get the methodologist's `launch`, run them as detached jobs, write the
  report, get `accept`, enter the verdict in the findings register (§Two tracks).
- **Sealed reads** (solo mode; team: the evaluation owner gates them): once per milestone gate,
  logged in `docs/bench/sealed_reads.md`, reported as is, never optimised against.
- **Real-mode close-outs** that cost no money.
- **Dependencies.** Add one when it is worth it: it saves real work or is clearly better than
  what we would build, it is well maintained and widely used, and its licence is permissive and
  compatible. Prefer an optional extra when heavy. It goes in the task file's own line and
  `plan/CONVENTIONS.md` §Dependencies on a `plan/` branch, logged as `ORCH` plus an inbox FYI.

## Reserved
Solo: reserved for the human. Team: for the role named in `OWNERS.toml` `[reserved]`.
- Any paid spend: API keys, cloud LLM runs, rented GPUs, a spend cap above 0.
- Credentials, repository settings, visibility, licensing, publishing a release.
- Force-pushes to `main`, history rewrites, deleting unmerged work that is not the decider's own.
- Changing this card's delegation, and widening the authority of any agent definition.
- Any PR that touches `docs/agents/ORCHESTRATOR.md`, `plan/RULES.md` §2/§4, `scripts/hooks/`,
  `scripts/audit_pr.py`, `.github/workflows/`, `.github/CODEOWNERS`, `OWNERS.toml`, `rulings/`
  or `.claude/settings*.json`, or that weakens any merge gate or mechanical check. The decider
  prepares it, files it in the inbox, and does not merge it.
- Gate decisions (continue / narrow / stop a milestone), the value gate, and the strategy review
  the stop rule triggers.

When one of these blocks progress, the decider writes it to `docs/memory/HUMAN_INBOX.md`
(newest first: date, what, why it blocks, the recommendation; team: an issue with the owning
role's label) and moves on to the next unblocked work.

**Waiting is the worst option.** A question the decider can answer with a recommendation is not
a STOP. The decider takes its recommendation, logs it as `ORCH`, files it in the inbox as
"FYI — decided, tell me to revert", and keeps working. The autopilot stops only for §Reserved
items, and only once no unblocked work remains. An action the permission system denied is not
retried and not routed through another agent: it goes to the inbox.

## Merge gates (all five, every PR)
1. CI green on the PR (`gh pr checks <n>`), and `scripts/audit_pr.py` PASS in the PR body. A
   `loc_budget` FAIL that is the only FAIL, with a logged split decision (gate 4), satisfies it.
   **Solo mode with Actions off:** `bash scripts/local_ci.sh <n>` must print `LOCAL-CI PASS` for
   the PR's **current** head SHA, rebased onto current main; paste that line in a PR comment.
2. A fresh `auditor` pass whose verdict is `APPROVE`, or `REQUEST-CHANGES` whose every blocking
   row the fix round resolved (re-audited when the fix touched code) or the decider ruled on and
   logged.
3. The decider has read DEVIATIONS and the diff against the task file — the read a human
   reviewer would give: design taste, plan bugs, what neither layer catches.
4. LOC within budget, or a split decision logged.
5. Every dependency is `done` on `main`; the branch rebases cleanly.

A failing gate is never waived to unblock a wave. A gate-2 pass by decider override is named in
the wave report **and** filed in the inbox as an FYI. **Team mode adds risk tiers:** contracts,
harness, rulings, plan expansions and quality-feature promotions also need a human code-owner
approval (`.github/CODEOWNERS`, branch protection).

## Decision log
Every decision is one bullet in the decider's branch decisions file
(`docs/memory/decisions/<branch>.md`): `- ORCH <date> <PR or topic>: <decision> — <reason>.`
The log is how the human audits the delegation; a decision that is not logged did not happen.

## Separation that does not change
The decider dispatches and decides; it does not implement. Code goes through `coder`,
`showcaser` or `fixer` under the TDD protocol; judgment of a diff through a fresh `auditor`;
judgment of an experiment through a fresh `methodologist` (`docs/agents/METHODOLOGIST.md`),
before each run or spike launches and before each verdict enters the findings register. The
decider never edits a PR's code, never answers its own audit or methodologist pass, and never
merges a PR it wrote without an independent auditor pass (plan PRs included).

## Two tracks
Work runs on one of two tracks. The **research track** answers "does this lever help?":
decider-run scratch scripts under `tmp/<milestone>/<spike-id>/`, launched as detached jobs
(`scripts/run_jobs.py start --kind spike`) on **dev data only, never a sealed read**, never
library code. The only thing that enters the repo is the report under `docs/bench/spikes/`
(template `docs/bench/spikes/TEMPLATE.md`) with its committed inputs, on a `spike/<id>` branch
in the `spike` phase. No TDD; instead the validity checklist and the methodologist pass, before
launch and on the verdict. The verdict is `promote`, `drop` or `inconclusive`, and becomes a
findings row whichever way it goes. The **product track** is task files, TDD, audit and the
merge gates. A quality feature enters it only as a spike that ended in `promote`, cited in its
task file's `## Why`; infrastructure and correctness PRs enter directly and say
`Track: product (infrastructure)`. Team mode: a spike is pre-registered (a spike-proposal issue)
before it runs, so two people do not run the same spike and nulls stay visible.

## Runs are jobs
A long run (a milestone run, a sealed read, a benchmark, a spike job) is a detached job, not a
wave step.
- Start it with `python scripts/run_jobs.py start --id <id> --kind milestone|sealed|bench|spike
  --results <path> -- <cmd>` and end the step. Never watch a run inside a session. The job runs
  in a worktree pinned to the commit it started on.
- A wave never waits on a run. Lean runs (small footprint, frequent checkpoints) run beside
  work; a greedy milestone run runs alone (`--hold-suites`), started when it is due. The mode is
  a label only and never changes results (pin that with a test: lean equals greedy at a seed).
- Runs share caches: no run repeats work an earlier run did; a variant runs only the changed
  side against the earlier row; a cap is sized from history (prior wall × 1.5).
- `WAIT-RUNS` as the first line of the next prompt only when nothing but a running job remains.
- On a `STALE` job, check the machine and the log; if the run is dead, `stop` it. A run that
  looks dead is killed, not nursed. `move` changes a job's commit only for a change proven
  result-invariant, logged.

## Context hygiene
One wave per orchestrator session. A wave ends by writing `.agent/next_prompt.md` (two lines:
the next action and its governing document) and a handoff file. `scripts/autopilot.py` runs
sessions back to back, each with a fresh context (`plan/PARALLEL_GUIDE.md` §Next-step prompt).
