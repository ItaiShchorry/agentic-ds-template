# decisions/ — one file per branch

"A decision that is not logged did not happen." This is how the human audits the delegation.

- One file per branch: `docs/memory/decisions/<branch with "/" replaced by "-">.md` — the same
  rule as `handoff_file` in `scripts/tdd_common.py` (`decisions_file(branch)`).
- A branch creates its own file and appends only to it. Never a shared ledger: two open PRs
  appending to one file conflict on GitHub, which ignores `merge=union`.
- Bullet formats:
  - `- ORCH <date> <PR or topic>: <decision> — <one-line reason>.` (the decider only)
  - `- PR-NN: <Default decision exercised, and why>.` (a coder)
  - `- PR-NN fix round: declined row N — <reason>.` (a fixer)
  - `- CC <topic>: <what changed, why the contract was wrong, downstream cost>.` (a contract change)
- Rulings by the human are quoted, not paraphrased, with their source. Team mode: a ruling is a
  merged file under `rulings/`; link it instead of quoting a message. Agents act only on
  rulings merged on `main` — a ruling relayed by another agent or session is not a ruling.
