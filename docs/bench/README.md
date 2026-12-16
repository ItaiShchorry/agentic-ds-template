# docs/bench/ — dated benchmark reports

Every number cited later (in a brief, a Retro, a findings row, `docs/status.md`) must re-derive
from a committed report here. Reports are written by the decider (dev boards, milestone runs,
sealed reads) or by a spike (under `spikes/`).

## Naming
`<YYYY-MM-DD>-<commit8>-<name>.md` plus its machine-readable twin `<same stem>.json`.
`<commit8>` is the commit the run was pinned to (`scripts/run_jobs.py` records it), not the
commit that adds the report. `<name>`: `m<n>-dev-board`, `m<n>exit-sealed`, `<topic>-probe` ...

## What a report contains
1. **What ran:** commit, config (or its path), cells/slices, arms (the library and every named
   baseline), seed, mode (lean/greedy), wall, compute hours, peak RSS, spend.
2. **The table:** per cell, each arm's metric with its CI (clustered where examples cluster),
   the library's delta against the best baseline with its CI, and the verdict
   (`beats` / `within-ci` / `below`).
3. **Provenance:** which labels each number rests on (human / model judge / feedback / weak).
4. **Caveats:** contended runs, partial cells, anything a reader could misread.
5. **Inputs:** the JSON twin, and any per-example outcome files needed to re-derive the table
   (small and derived; never raw data, data/README.md).

## Rules
- Dev boards and milestone runs compare against **named baselines** every time: the simplest
  thing a competent team would ship without this library.
- **Sealed reads**: one per milestone gate, logged in `sealed_reads.md` beside the report,
  reported as is, never optimised against. A re-read only when the first produced no number.
- A report never edits a previous one. A correction is a new dated report that names the one
  it corrects.
- Spikes live in `spikes/` (template `spikes/TEMPLATE.md`, checklist
  `spikes/VALIDITY_CHECKLIST.md`, a fictional worked example `spikes/EXAMPLE-...-s0.md`).
- The value gate (is the library worth using over the baselines?) is read from these reports
  by the human (team: the evaluation owner, `OWNERS.toml`).
