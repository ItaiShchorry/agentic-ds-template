# {{PROJECT_NAME}} — agent guide

<!-- FILL: one sentence: what the library decides, for whom, on what data. -->
Plan of record: `IMPLEMENTATION_PLAN.md` and `plan/ROADMAP.md`. Your PR's task file
(`plan/tasks/PR-NN.md`) is your spec; this file is how to work.
**Precedence: task file > `plan/RULES.md` > this file > your judgment.** Two of them in
conflict → stop and ask (draft PR `QUESTION: <topic>`). Improvising is the one unrecoverable error.

## Golden rules
1. TDD is mechanical here: `scripts/tdd red` → failing tests → `scripts/tdd green` → code.
   Hooks reject anything else. If you cannot write the failing test, you do not understand
   the task: reread the task file, then ask. A push whose head is a `red(...)` commit skips the
   pre-push suite, so a `QUESTION:` PR can carry its failing tests.
2. `src/template_pkg/contracts/` is FROZEN. Change it only on a `contract-change/<topic>` branch.
3. Never weaken a test, never `type: ignore`, never add a dependency the task file does not list.
4. Stuck after 2 real attempts → stop and write findings in the PR. Do not thrash.
5. Before ending any session, write `docs/memory/handoff/<branch>.md` (template: `docs/memory/HANDOFF.md`).
6. **Measure before you build.** A quality feature needs a committed spike with a `promote`
   verdict before any task file (`docs/agents/ORCHESTRATOR.md` §Two tracks). Infrastructure and
   correctness work goes straight to the product track and says so.
7. Every result, hit or miss, becomes a row in `docs/memory/findings.md`. A result that is not
   a row is lost at the next design session.

## Commands
```
pytest -m "not integration and not slow" -q   # fast suite: the hooks' inner loop (<30 s)
pytest -m "not integration" -q                # everything offline: pre-push, CI, the DoD
mypy --strict src/                            # zero errors
ruff check . && ruff format .                 # lint + format
scripts/tdd status                            # phase, branch tag, commit history
scripts/new_pr.sh NN slug                     # start pr-NN-slug (sets core.hooksPath)
scripts/new_pr.sh plan slug | spike id        # plan/<slug> (PLAN) | spike/<id> (SPIKE)
python scripts/audit_pr.py                    # self-audit before requesting review
python scripts/test_select.py                 # which tests the hooks will run, and why
python scripts/run_jobs.py list               # long runs as detached jobs
bash scripts/local_ci.sh <pr>                 # CI checks locally while Actions is off
```
Local hooks (green, refactor, pre-push) run only the tests a change can reach, from a static
import graph (`scripts/test_select.py`); every doubt falls back to the full suite (conftest,
pyproject, contracts/, scripts/, data, test helpers, deletions, relative imports in tests/,
an empty change set). A test file that passed on identical inputs is skipped except for a
seeded sample (`scripts/test_cache.py`). Suites queue behind a per-user lock
(`scripts/suite_lock.py`). `PROJECT_FULL_SUITE=1` forces everything; CI always runs everything.
**Tests use absolute imports only** (tests/ is not a package).

## Phases (`plan/RULES.md` §6)
`red` tests/ only, must fail · `green` src/+tests/, must pass · `refactor` suite passes, no
assert line changed · `docs` *.md, docs/, plan/ · `showcase` walkthroughs and showcase-owned
docs, no tests · `spike` tmp/ and docs/bench/spikes/ only, no tests (research track).
Branch tags: `pr-NN-slug` → `PR-NN` · `plan/<slug>` → `PLAN` · `spike/<id>` → `SPIKE` ·
`contract-change/<topic>` → `CC`. Any other branch cannot commit.

## Map
```
src/template_pkg/contracts/   frozen types + protocols        src/template_pkg/evaluation/  metrics, sealed reads
tests/                    tests; tests/tooling/ = harness  scripts/                  hooks, audits, jobs, autopilot
plan/                     rules, roadmap, tasks, waves     docs/agents/              role cards
docs/memory/              handoffs, decisions, findings    docs/bench/               dated reports, spikes, sealed log
data/                     never committed; README only     rulings/                  team mode: merged rulings
```
<!-- FILL: one line per package as milestones add them. Each package has its own CLAUDE.md. -->

## Domain facts you will otherwise get wrong
<!-- FILL: 3-6 bullets. The facts a new agent gets wrong on day one. Examples of the shape:
- "Every (query, item) needs an ABSOLUTE calibrated decision, not a rank."
- "Raw model scores are not probabilities; only calibrated output is in [0, 1]." -->
- Splits are temporal (or grouped) unless the task file says otherwise; a random split of
  time-ordered or clustered data leaks (`data/README.md`).
- Label provenance (human / model judge / feedback / weak rule) rides on every metric. Never
  mix sources silently in one number.
- Dev numbers are dev numbers. A held-out (sealed) window is read once per gate, logged in
  `docs/bench/sealed_reads.md`, and never optimised against.
- If a quality test fails on the synthetic fixture, suspect your code before the data.

## Lever ranking (rank work by the lever it pulls)
<!-- FILL: rewrite the sizes for your field; keep the habit. -->
| rank | lever | typical size |
|---|---|---|
| 1 | Labels and data (more, cleaner, better-targeted) | largest |
| 2 | Base model / representation | large |
| 3 | Problem formulation (what is predicted, at which unit, with which loss) | large if wrong |
| 4 | In-domain training / fine-tuning | medium to large |
| 5 | Decision layer (calibration, thresholds, policies) | medium |
| 6 | Hygiene (avoiding mistakes, leakage, bugs) | no true gain, prevents loss |
| 7 | Tricks (ensembling noise, augmentations, minor knobs) | ±1 point |
Design from your own evidence first (error reading, stage headroom, what a free agent did that
the library cannot). Literature chooses *how*, not *what*. A rank-7 item needs a spike first.

## Agents (`plan/PARALLEL_GUIDE.md` is the dispatch loop)
- **Decider** — the session you open (strong model). `docs/agents/ORCHESTRATOR.md`. Dispatches,
  answers `QUESTION:` PRs, merges behind the gates, runs design sessions, logs every decision as
  `ORCH` in `docs/memory/decisions/<branch>.md`. Never implements, never audits its own work.
- **coder** (`.claude/agents/coder.md`) — one PR, one worktree, TDD; ends at "PR opened".
- **auditor** (`.claude/agents/auditor.md`, `docs/agents/AUDITOR.md`) — read-only code review;
  emits a `VERDICT` block. Findings only.
- **fixer** (`.claude/agents/fixer.md`) — one fix round on one `VERDICT`; resolves, declines or
  escalates each row. Ends at "pushed".
- **showcaser** (`.claude/agents/showcaser.md`) — the phase-S PR closing each milestone:
  walkthroughs, capability map, E-id verdicts. No TDD, no tests, never touches `src/`.
- **methodologist** (`.claude/agents/methodologist.md`, `docs/agents/METHODOLOGIST.md`) —
  read-only experiment review: before a run launches and before a verdict enters the register.
Reserved for the human (team mode: the owning role in `OWNERS.toml`): paid spend, credentials,
repo settings, harness and gate files, strategy. Blocked items go to `docs/memory/HUMAN_INBOX.md`
with a recommendation; the decider moves on.

## Skills (`.claude/skills/`)
`project-pr` (one PR start to finish, DoD verbatim) · `tdd-protocol` (phases, rejections and
fixes) · `contract-change` · `orchestrate` (the decider's per-session checklist) ·
`milestone-design` (value brief, then wave-schedulable PRs) · `showcase` (milestone close,
E-id verdicts) · `learnings-review` (end-of-milestone review) · `scout` (optional weekly
outside-in proposals).

## Memory (`docs/memory/`)
`handoff/<branch>.md` (the baton) · `decisions/<branch>.md` (ORCH lines, Defaults, declines) ·
`findings.md` (the register every design maps) · `gotchas.md` (one line per quirk) ·
`HUMAN_INBOX.md` (reserved items, FYIs) · `docs/status.md` (the human's one page).
