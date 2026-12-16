# Sealed-read log

Append one row per read of any held-out (sealed) window, by anyone, for any reason. "Read once"
holds only if every read counts: otherwise a team overfits the test set together, one
reasonable look at a time. Solo: the decider reads and appends. Team: the evaluation owner
(`OWNERS.toml`) approves each read before it runs, and the row names them.

Rules: one read per window per milestone gate. A re-read only when the first read produced no
number (the row says so and links the failed attempt). The result is reported as is and never
optimised against: no knob is changed because of a sealed number before the next gate. Spikes
never read sealed data.

| date | window / cell | milestone gate | commit | read by | approved by | report | re-read? (why) |
|------|---------------|----------------|--------|---------|-------------|--------|----------------|
