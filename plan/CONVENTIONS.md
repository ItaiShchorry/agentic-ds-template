# CONVENTIONS — cross-cutting reference

## Tooling (fixed)
Fast suite (green/refactor hooks): `pytest -m "not integration and not slow" -q`, budget 30 s.
Everything (pre-push, CI, the DoD): `pytest -m "not integration" -q`. `integration` = network or
a service; `slow` = deterministic and offline but expensive.
Python ≥ 3.11 · hatchling · ruff (line 100) · mypy --strict on src/ · pytest + hypothesis ·
coverage gate <!-- FILL: e.g. 85 --> · CI jobs: lint, types, unit (+coverage), tdd-audit, audit.

## Dependencies
<!-- FILL: the exhaustive list. Anything else is a plan change the decider may make when it is
worth it (well maintained, widely used, permissive licence; heavy → an optional extra), logged
as ORCH plus an FYI in docs/memory/HUMAN_INBOX.md. Coders never add one the task file omits. -->
core: (none yet)
dev: pytest pytest-cov pytest-xdist hypothesis ruff mypy

## Public API surface
`src/{{PACKAGE}}/__init__.py` re-exports define it. Everything else is importable but unstable.
<!-- FILL: the names, as they land. -->

## Errors (audited every PR)
`<What failed>: <violated constraint, actual vs required>. <One concrete remedy.>`
e.g. `SplitError: eval window starts 2024-03-01, before the train window ends (2024-03-15).
Remedy: move eval_start to >= 2024-03-15 or shorten the train window.`

## Data and evaluation
See `data/README.md` (splits, leakage, provenance) and `src/{{PACKAGE}}/evaluation/CLAUDE.md`
(sealed reads, paired comparisons with CIs). Bench reports follow `docs/bench/README.md`.

## Parallel execution
`plan/execution/M<N>_execution_plan.md` = the DAG, waves and collision map for a milestone
(SPLIT_GUIDE output). `plan/PARALLEL_GUIDE.md` = the orchestrator's loop. Every task file
carries `## Touches`, the footprint the collision map is computed from.

## Memory and traceability
`docs/memory/handoff/<branch>.md` = the baton, one file per branch. `docs/memory/decisions/
<branch>.md` = ORCH decisions, coders' Defaults, fixers' declines, contract migration notes.
`docs/memory/findings.md` = the findings register. `docs/memory/gotchas.md` = quirks.
Every PR description links its task file.
