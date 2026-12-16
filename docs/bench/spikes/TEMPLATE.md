# Spike <id>: <one-line question>

Research track (`docs/agents/ORCHESTRATOR.md` §Two tracks). A spike is a decider-run scratch
script under `tmp/<milestone>/<id>/`, launched as a detached job
(`python scripts/run_jobs.py start --kind spike ...`), on **dev data only, never a sealed
read, never library code**. This report is the only thing that enters the repo, on a
`spike/<id>` branch in the `spike` phase (`scripts/new_pr.sh spike <id>`, `scripts/tdd spike`).
Copy this file to `docs/bench/spikes/<date>-<commit8>-<id>.md` and fill every section; a
section that cannot be filled says why. The checks behind each section are
`docs/bench/spikes/VALIDITY_CHECKLIST.md`.
Team mode: the plan (§1-§5) is pre-registered as a spike-proposal issue before the run.

## 1. Question
One sentence. The lever it serves (CLAUDE.md §Lever ranking: 1 labels/data · 2 base model ·
3 formulation · 4 in-domain training · 5 decision layer · 6 hygiene · 7 tricks). Where the
question came from (an error reading, a headroom table, a findings row, a scout pick).

## 2. Cells and why they can decide it
The cells (datasets, slices, time windows), each with its dev MDE80 (the minimum detectable
effect at 80 % power) and how it was computed. A cell whose MDE80 is above `MDE_BAR` is listed
but cannot decide. If no deciding cell exists, stop here: the verdict is
`inconclusive (no deciding cell)`.
Hand MDE80 recipe, until the project has a power ledger: the clustered bootstrap SE of the
metric difference (base vs best baseline) on the cell's dev data × 2.80 (z_0.975 + z_0.80),
naming which run it came from.
<!-- FILL (once per project): MDE_BAR and its unit, e.g. 0.05 F1; where the power ledger lives. -->

## 3. The pipeline it runs on
The pipeline the library actually picks on each cell at this commit (or the named pipeline
containing the stage the spike acts on), and the **precondition** the spike needs, stated and
checked in the script with an assert (e.g. "the model under test is in the chosen pipeline",
"false positives exist in the error sample": `assert fp > 0`).

## 4. The comparison
Base vs variant, **paired** on the same dev examples; the clustered CI method (clusters = the
unit examples group by — user, query, entity, day; 1,000 resamples; seed 1337); the metric(s);
the minimum effect expected before the run. Diagnostic spikes (no delta claimed) say so and say
what they measure instead (bounds, error classes, headroom).

## 5. Methodologist pass (before launch)
The `METHOD-VERDICT` block (launch / revise / refuse) of the read-only methodologist session,
pasted verbatim, with the session id. One block per round. No launch without `launch`.

## 6. Run
Job id (`python scripts/run_jobs.py list`), commit, mode (lean/greedy), cache dir, cap (from
history × 1.5), wall, compute hours, peak RSS, spend ($0 unless the owner approved otherwise).
Failed attempts are listed too, with their cause.

## 7. Result
The table: per cell, base and variant with CIs, delta [CI], MDE80, power at the observed delta.
**Every null shown as it is.** An upper bound is labelled "upper bound", never summed with
another, and kept apart from metric artefacts.

## 8. Verdict
One of: **promote** (a product-track task file follows, citing this report in `## Why`),
**drop** (the knob or idea is quarantined; say for which cells), **inconclusive** (the reason,
and the cost of resolving it). Then the methodologist pass on the verdict (`accept` /
`regrade:<status>`), pasted verbatim. Then the findings rows this spike writes (always at least
one, whichever way the verdict goes), with their ids.

## 9. Committed inputs
Every file the numbers come from, repo-relative and committed with this report: the script
copied from `tmp/` into `docs/bench/spikes/<id>/`, score dumps or per-example outcome files
(small, derived, no raw data — data/README.md), the exact commit and config.

## 10. Claim (machine-readable, for a validity grader)
```json
{"subject": "<spike id>", "cells": ["..."], "on_chosen_pipeline": true,
 "precondition_held": true, "single_cell_reason": null, "paired": true,
 "clustered_ci": [0.0, 0.0], "delta": 0.0, "mde80": 0.0, "mde_bar": 0.0,
 "verdict": "promote|drop|inconclusive", "inputs": ["docs/bench/spikes/<id>/..."]}
```
