# evaluation/ — metrics, reports, sealed reads

## Purpose
How the library is judged: metrics with CIs, dated bench reports (docs/bench/README.md) and
the sealed-read protocol. Stub until the first milestone fills it.
<!-- FILL: the metrics behind your outcome bars and the named baselines. -->

## Invariants
- **Sealed reads, once.** Each held-out window is read once per milestone gate by the
  evaluation owner (solo: the decider), logged in `docs/bench/sealed_reads.md`, reported as it
  is and never optimised against. A re-read only when the first produced no number.
- **Temporal splits only** for anything with time in it (data/README.md §Splits). A random
  split needs an explicit `unsafe` flag and marks every report built on it.
- **Provenance on every metric.** Labels from different sources (human, model judge,
  feedback) are never mixed silently in one number.
- **Paired comparisons with CIs.** Base vs variant on the same examples; clustered bootstrap
  when examples cluster; 1,000 resamples, seed 1337 unless a task file says otherwise.

## Traps
- A number from dev data is a dev number, however good. Only a sealed read is held-out.
- A metric with no CI cannot support "neutral": below the MDE it is `untested`.

## Definition of done for this package
A new metric: a hand-computed worked example in its task file and a test pinning it.
