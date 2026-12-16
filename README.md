# agentic-ds-template

A forkable starting point for a **data-science library built by AI agents while humans steer**.
It packages an R&D method that ran for months on a real project — about 290 planned PRs, six
agent roles, one maintainer — with the project-specific parts taken out and the mechanisms kept:

- **Plan-driven.** Every milestone opens with a value brief (expected improvements with stable
  E-ids, cited research, a logged decision) and becomes numbered PRs with task files, scheduled
  in parallel waves from a computed collision map.
- **Mechanically enforced.** Git hooks run a TDD phase machine (red must fail, green must pass,
  scope-only docs/showcase/spike phases); a self-audit script, a frozen-contract guard, test
  selection with a safe fallback, five merge gates that are never waived.
- **Evidence first.** Ideas start as cheap spikes on dev data, reviewed by a methodologist before
  launch and on the verdict. Only a `promote` verdict becomes library code. Held-out data is read
  once per gate.
- **A learning loop.** Spikes, showcases, benchmarks and milestone reviews write every result —
  misses and invalid tests included — to one findings register that the next design must map.
  An optional weekly scout brings in sourced proposals from outside.
- **Memory that survives sessions.** Per-branch handoff and decision files, a gotchas file, an
  inbox for the human, a one-page status, and an autopilot that chains fresh sessions one wave
  at a time.
- **Solo or team.** The same files work for one maintainer; an optional team layer adds owners
  per reserved decision, a rulings log, server-side CI gates, issue-based inboxes and leases.

## Quickstart
1. **Use the template** (GitHub "Use this template", or copy the directory) and `git init` if
   needed. Python ≥ 3.11, git, and the GitHub CLI (`gh`) for PR work. Claude Code for the agents.
2. **Initialise** (renames the package, fills placeholders, lists the `FILL` slots left for
   you), check it, and commit the result on `main` **before the hooks are on** (the hooks
   refuse every commit on `main` by design: work happens on tagged branches):
   ```sh
   python scripts/init_template.py --name "Churn Radar" --package churn_radar
   python -m venv .venv && . .venv/bin/activate     # Windows: .venv\Scripts\activate
   pip install -e ".[dev]"
   pytest -q && mypy --strict src/ && ruff check .
   git add -A && git commit -m "Initialise from template"
   ```
3. **Fill the slots** that matter first: `CLAUDE.md` (one-line purpose, domain facts, lever
   sizes), `data/README.md` (sources, splits, sealed windows), `plan/CONVENTIONS.md`
   (dependencies, coverage floor), `IMPLEMENTATION_PLAN.md` §1-§3 (problem, baselines, lever
   prior). Do it on a plan branch, which also installs the hooks (`core.hooksPath`):
   `sh scripts/new_pr.sh plan bootstrap && sh scripts/tdd docs`, then commit
   `docs(PLAN): ...` and open the PR.
4. **First milestone design session.** Open Claude Code at the project root and ask it to act
   as the decider: *"Run .claude/skills/milestone-design/SKILL.md for M1."* It writes
   `plan/value/M1-value-brief.md`, names the spikes to run first, then task files, ROADMAP rows,
   budgets and `plan/execution/M1_execution_plan.md`, on a `plan/` PR audited by a fresh auditor.
5. **First spike.** `scripts/new_pr.sh spike s1-<topic>`, `scripts/tdd spike`, copy
   `docs/bench/spikes/TEMPLATE.md`, get the methodologist's `launch`
   (`.claude/agents/methodologist.md`), run the scratch script under `tmp/` as a job
   (`python scripts/run_jobs.py start --kind spike ...`), write the report and the verdict, get
   `accept`, add the findings row. `docs/bench/spikes/EXAMPLE-...-s0.md` is a fictional worked
   example of the whole flow.
6. **First wave.** *"Orchestrate M1 wave 1 per plan/PARALLEL_GUIDE.md."* The decider dispatches
   coders, auditors and fixers, and merges behind the gates. Chain later waves with
   `python scripts/autopilot.py`.

## Map
| Path | What it holds |
|---|---|
| `CLAUDE.md` | the agent guide: golden rules, commands, phases, map, domain facts, lever ranking, roles |
| `IMPLEMENTATION_PLAN.md` | the reference plan skeleton: problem, baselines, lever prior, milestones |
| `plan/` | RULES (DoD, phase table), CONVENTIONS, ROADMAP, SPLIT/PARALLEL guides, task / value-brief / learnings-review / execution-plan templates, team claims |
| `.claude/agents/` | coder, auditor, fixer, showcaser, methodologist |
| `.claude/skills/` | project-pr, tdd-protocol, contract-change, orchestrate, milestone-design, showcase, learnings-review, scout |
| `.claude/settings.json` | Claude Code hooks: contracts guard, ruff on edit, TDD status at session start |
| `docs/agents/` | role cards: ORCHESTRATOR (decider, §Reserved, §Two tracks), AUDITOR, METHODOLOGIST, STE writing style |
| `docs/memory/` | HANDOFF template, `handoff/`, `decisions/`, findings register, gotchas, HUMAN_INBOX |
| `docs/bench/` | dated report convention, sealed-read log, `spikes/` (template, validity checklist, worked example) |
| `docs/status.md`, `docs/capabilities.md` | the human's one page; the capability map |
| `scripts/` | TDD machine and hooks, audit_pr / audit_tdd, test_select, test_cache, suite_lock, run_jobs, autopilot, local_ci, budgets, init_template |
| `src/template_pkg/` | the package skeleton: frozen `contracts/` (one example protocol), `evaluation/` stub |
| `tests/` | conftest, an example test, `tooling/test_tdd_hooks.py` (the phase machine end to end) |
| `data/README.md` | data handling, temporal/grouped splits, leakage, provenance (data itself never committed) |
| `walkthroughs/` | consumer code the showcase owns |
| `OWNERS.toml`, `rulings/`, `.github/` | the team layer: owners per reserved item, rulings log, CODEOWNERS, CI, issue and PR templates |
| `docs/TEMPLATE_NOTES.md` | provenance, what was dropped from the source scripts, known gaps |

## Solo and team modes
**Solo (the default).** One maintainer ("the human") holds every reserved item: paid spend,
credentials, repo settings, harness and gate files, strategy. An orchestrator session — the
decider — runs everything else and logs every decision. Enforcement is local (git hooks); with
GitHub Actions off, `scripts/local_ci.sh <pr>` is merge gate 1. The inbox is
`docs/memory/HUMAN_INBOX.md`.

**Team (optional; a design proposal, not yet tried).** Switch on in stages:
1. *One team, one milestone:* turn on `.github/workflows/ci.yml` as required checks with branch
   protection and a merge queue; fill `.github/CODEOWNERS`; start the `rulings/` log.
2. *Roles and queues:* set `mode = "team"` in `OWNERS.toml` with people per role; use the inbox
   issue template with `role:*` labels instead of `HUMAN_INBOX.md`; pre-register spikes with the
   spike-proposal issue template.
3. *Parallel milestones:* leases and PR-number ranges in `plan/claims/`; every sealed read in
   `docs/bench/sealed_reads.md` approved by the evaluation owner; a shared job queue behind
   `scripts/run_jobs.py`'s `Registry`/`Deps` seam.
People own units (a spike, a PR), not milestones; agents act only on rulings merged on `main`.

## Licence
MIT (see `LICENSE`). A project created from the template may keep MIT or replace `LICENSE` with its own.
