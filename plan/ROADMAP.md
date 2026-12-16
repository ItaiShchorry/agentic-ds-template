# ROADMAP — single source of task status

Statuses: `todo` → `in-progress` → `in-review` → `done`. `deferred` = planned, not dispatched
until a re-plan revives it (the reason is in a decisions file). Updating this table is part of
every PR's Definition of Done (open and close). Take the first `todo` whose deps are `done`.
Phases: `0` harness · `P` product · `S` showcase (the last PR of each milestone). Spikes are not
rows here; they live in `docs/bench/spikes/` and the findings register.
`scripts/audit_pr.py` reads the **Spec** column (6th) to find a PR's task file; keep the order.
Team mode: only the milestone's decider edits that milestone's rows (`plan/claims/README.md`).

| PR | Slug | Phase | Depends | LOC | Spec | Status |
|----|------|-------|---------|-----|------|--------|
