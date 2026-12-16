# Template notes — provenance, what was dropped, known gaps

## Provenance
This template is generalised from a real project: a Python library for a ranking-and-decision
problem, built over about four months by AI agents (a decider session, Sonnet coders, Opus
auditors, fixers, showcasers and, late on, a methodologist) steered by one maintainer — about
290 planned PRs and 870 commits. Every rule here has a reason, usually a failure that happened
first; the role cards, skills and `docs/memory/gotchas.md` keep the reasons beside the rules.

What was kept: the mechanisms (roles and the separation between them, the reserved list, the
plan machinery, the TDD phase machine and hooks, the audits, test selection and caching, the
suite lock, run jobs, the autopilot, the memory layout, the research track, the findings
register, the learning loop, the scout). What was removed: the domain (its contracts, registry
names, pipeline, decision layer, benchmark cells, sealed windows, MDE bars, run kinds and
dates), its PR history and milestone names, and every personal or organisational name.
Sections 1-10 of the method ran in practice. The team layer (§11, `OWNERS.toml`, `rulings/`,
`plan/claims/`, the issue-based inbox, server-side CI as source of truth) is a **design
proposal that has not been tried**.

## Placeholder conventions
- `template_pkg` — the import name of the package (directory `src/template_pkg/`, used in code,
  `pyproject.toml`, `scripts/project_config.py`, `.github/CODEOWNERS`).
- `{{PACKAGE}}` — the same name inside prose and code examples in documents.
- `{{PROJECT_NAME}}` — the human-readable project name.
- `<!-- FILL: ... -->` (or `FILL:` inside code comments and TOML) — a project-specific slot.
  `python scripts/init_template.py` replaces the first three everywhere and lists the `FILL:`
  slots left, by file.
- Environment variables have fixed names that survive the rename: `PROJECT_FULL_SUITE`,
  `PROJECT_NO_TEST_CACHE`, `PROJECT_SUITE_LOCK_HELD`.

## Script by script: what was kept, changed or dropped
| Script | Kept | Changed / added | Dropped |
|---|---|---|---|
| `tdd`, `tdd_cli.py`, `tdd_common.py` | phase state per branch, branch tags, prefix grammar, handoff/decisions file naming | **`spike` phase** (scope `tmp/**`, `docs/bench/spikes/**`, no tests) and **`spike/<id>` → `SPIKE` tag**; showcase scope points at `.claude/skills/showcase/` | — |
| `hooks/*`, `hooks_impl.py` | red must fail, green must pass + selected suite, refactor assert guard, docs/showcase scope, commit-msg tag check, pre-push (red head skips suite), interpreter receipt, suite lock, test cache | package name from `project_config.py`; spike handler; a spike-only diff skips the pre-push suite like a showcase-only one | — |
| `audit_tdd.py` | whole-branch audit, red-before-green, per-phase scope, `--replay` | spike scope | — |
| `audit_pr.py` | frozen zone, DEVIATIONS, LOC budget, TDD history, coverage delta, doc caps, handoff entry, Acceptance byte-match | **`spike_cited`, on by default** (the spike rule, mechanically; `--no-spike-cited` skips it) | the `registry_names` check (an AST scan tied to the source's name enum); the bootstrap-PR carve-outs of the frozen zone; `frozen_ledgers` (protected a shared archive left over from the source's migration to per-branch files — there is no such archive here) |
| `test_select.py`, `test_cache.py`, `suite_lock.py` | all behaviour | names and env vars from `project_config.py`; lock and cache keyed by package name | — |
| `run_jobs.py` | detached jobs pinned to a commit and environment, registry, stale detection, park/unpark, move, sealed jobs run alone | kinds are `milestone`, `sealed`, `bench`, `spike`, `prefetch`, `other`; the `Registry`/`Deps` seam documented for a team's shared queue | the source's ML run kinds (`mr`, `ladder`); the run-cost predictor (a library module in the source) |
| `autopilot.py` | everything: STATE SWEEP, resume of unfinished waves, STOP re-fire, usage-limit waits, WAIT-RUNS, no-progress breaker, auth-expiry stop | docstrings only | — |
| `claude_hooks.py` | contracts guard, ruff on edit, TDD status at session start and before commits, the `python -` guard | contracts path from `project_config.py` | bootstrap-PR carve-outs |
| `local_ci.sh` | fresh detached worktree at the PR head, the CI checks, the PASS/FAIL line, rebased-onto-main check | moved from an untracked `.agent/` file into `scripts/`; interpreter and nesting detected; coverage floor from `COV_FLOOR` | machine-specific interpreter path |
| `new_pr.sh` | `pr-NN-slug` and `plan/<slug>` bootstrap, hooks path set relative to the toplevel | `spike <id>` mode | — |
| `budgets.toml` | the format | empty | every budget row |
| `init_template.py` | — | new | — |

Also not ported: the source's harness test suite (dozens of tooling tests); the template ships
one end-to-end test of the phase machine (`tests/tooling/test_tdd_hooks.py`). The source's CI
had a docs-only shortcut job and tooling checks of the execution plan against ROADMAP; those
are not here. CI gained an `audit` job (audit_pr.py on the PR body).

## Did the spike phase land?
Yes. `scripts/tdd spike` on a `spike/<id>` branch allows only `tmp/**` and
`docs/bench/spikes/**`, runs no tests, and is checked again by `audit_tdd.py` in CI.
`tests/tooling/test_tdd_hooks.py::test_spike_phase_allows_reports_and_rejects_source` pins it.
Note that `tmp/` is git-ignored: scratch scripts reach a commit only when copied into
`docs/bench/spikes/<id>/` (the committed-inputs rule) or force-added.

## Known gaps
- **Team layer untested.** OWNERS, rulings, claims, the issue inbox, CODEOWNERS and the CI
  `audit` job have never run against a real team or a real GitHub repository.
- **No consistency check between an execution plan and ROADMAP.** The source had one as a
  tooling test; a project should add it with its first execution plan (a harness PR).
- **No validity grader, power ledger or dashboard.** The spike report's §10 claim block is
  shaped for a grader; building one is a good early harness PR. Until then the strategy stop
  rule and the validity checklist are read by hand.
- **The autopilot and `local_ci.sh` need `claude` and `gh`** and an `origin` remote; they are
  not exercised by the template's own tests.
- **Interpreter gap.** Local CI uses whatever Python is installed; CI pins one. Newer stdlib
  APIs can pass locally and fail in CI. State the gap in `gotchas.md` or pin the local version.
- **Platform.** The hook machinery was developed on Windows (Git for Windows) and is written to
  be POSIX-portable; the template's own verification ran on Windows only.
- **Doc line caps** (200 per CLAUDE.md, 150 per SKILL.md, checked by `audit_pr.py`) get harder
  to hold as a team grows the docs.
- **Held-out data ages.** Reading the same sealed windows at every gate slowly turns them into
  dev data; the template says to rotate windows but has no mechanism for it.
