# Validity checklist — for every spike and every milestone run

Every spike report (`TEMPLATE.md`) and every milestone-run verdict is checked against this list
twice by the methodologist (`docs/agents/METHODOLOGIST.md`): before launch (can it answer?) and
before the verdict enters `docs/memory/findings.md` (does it hold?). An item that cannot hold
says why; it is never silently skipped. A verdict that fails an item enters the register as
`invalid-test` or `untested`, never as a result.

| # | Item | Holds when | Typical failure it catches |
|---|---|---|---|
| 1 | **Power first** | At least one cell has MDE80 ≤ `MDE_BAR`, and the expected effect is above it. A null on a non-deciding cell is `untested`, not `neutral`. | "No effect" read off a cell that could not have shown one. |
| 2 | **Paired** | Base and variant run on the same dev examples, same split, same seed. | A difference that is just a different sample. |
| 3 | **Clustered CI** | The CI resamples the unit examples group by (user, query, entity, day): 1,000 resamples, seed 1337, method named. | A CI too narrow because examples are not independent. |
| 4 | **On the real pipeline** | The spike runs on the pipeline the library actually picks, with its precondition stated and asserted in the script. | Testing a stage the chosen pipeline does not contain; a variant applied where it cannot act. |
| 5 | **Dev data only** | No read of a sealed (held-out) window; the split is temporal or grouped as data/README.md requires. | Tuning against the test set, one reasonable look at a time. |
| 6 | **Stated bounds** | An "upper bound" is labelled, its derivation shown, never summed with another bound, and kept apart from metric artefacts. | Ceilings added up into a gain nobody can get. |
| 7 | **Committed inputs** | The script and every file the numbers come from are committed beside the report; the numbers re-derive from them. | A result nobody can re-derive; a verdict citing an uncommitted scratch file. |
| 8 | **Every null shown** | Every cell's result is in the table, including the ones that went the wrong way. | Cherry-picked cells; a sampling design open to cherry-picking. |
| 9 | **Verdict follows the data** | `promote` needs a CI excluding 0 on a deciding cell; the wording claims no more than the oracle measured. | A verdict that claims more than its measurement. |
| 10 | **Lever named** | The question names its lever (CLAUDE.md §Lever ranking). A rank-7 item states why it is worth a spike at all. | Effort spent on tricks while a data lever is open. |
| 11 | **Two cells, or a stated reason** | The verdict rests on two or more cells, or says why one cell is enough (and the claim is scoped to it). | A single-cell result generalised to the library. |

## Status values a verdict can take (findings register)
`helps` · `neutral` (only with power: item 1) · `hurts` · `untested` (no deciding cell, or no
measurement) · `invalid-test` (an item failed; the result is not evidence).

## Mechanical support
- `scripts/run_jobs.py` pins a run to its commit and environment (item 7's "exact commit").
- `python scripts/audit_pr.py` checks that a quality-feature task file cites a
  promoted spike report that exists (on by default, in CI and locally; `--no-spike-cited` skips it).
- A grader that reads each report's §10 claim block is a good early harness PR for a project.
  <!-- FILL: link it here when it exists. -->
