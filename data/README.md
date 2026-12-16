# data/ — handling, splits and provenance

**Nothing under `data/` is committed except this README** (`.gitignore`). Raw data, extracts,
caches and model weights live outside git. Commit only small, derived, non-sensitive artefacts
that a report needs to re-derive its numbers, beside the report (`docs/bench/`).

## Where the data lives
<!-- FILL: sources, how to fetch them (a script under scripts/ or a documented command), the
licence or agreement each source is under (licences are reserved for the human), the size, and
which fields are personal or sensitive. -->

| dataset | source | licence / agreement | fetch | sensitive fields |
|---------|--------|---------------------|-------|------------------|

## Splits (the leakage rules)
- **Time first.** Anything with a timestamp splits by time: train < calibration < dev <
  sealed, with no overlap and a gap where labels arrive late. A random split of time-ordered
  data leaks the future into training.
- **Group second.** Examples that share a user, customer, query, document, session or entity
  stay in one split (grouped split). Otherwise the model memorises the group.
- **Features are computed inside the split.** Any statistic (normalisation, target encoding,
  vocabulary, imputation, feature selection) is fitted on the training split only and applied
  to the others. A feature computed on the full table is leakage.
- **A random split needs an explicit `unsafe` flag**, and every report built on it says so.
- **Calibration and threshold-setting use their own split**, never the dev or sealed data they
  are judged on.
- **Sealed windows** are held out from everything — training, tuning, spikes, dev boards — and
  read once per milestone gate (`docs/bench/sealed_reads.md`). Rotate in unseen windows over
  time: the same sealed window read at every gate slowly stops being held-out.
<!-- FILL: the concrete windows and groups for this project, e.g.
train: 2023-01..2023-12 · calib: 2024-01 · dev: 2024-02..03 · sealed: 2024-04..05 (customer-grouped) -->

## Labels and provenance
- Every label carries its **source**: `human`, `llm-judge` (model and prompt version),
  `feedback` (implicit, e.g. clicks or outcomes), `weak` (a rule), `implicit-negative`
  (unlabelled treated as negative). A metric states which sources it rests on; sources are
  never mixed silently in one number.
- Implicit negatives are not judged negatives: count them as such only where the formulation
  says so, and report both readings when it matters.
- Label noise is measured, not assumed (an agreement sample, a re-label audit).

## Synthetic data for tests
Unit tests use small synthetic fixtures generated in code with a fixed seed (1337), separable
by construction, so a quality-test failure means the code, not the data. Never real data in
`tests/`.

## Privacy and security
No credentials, tokens or personal data in git, in issues or in reports. Aggregate before you
commit a derived artefact. <!-- FILL: the project's data-protection constraints. -->
