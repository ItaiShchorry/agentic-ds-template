<!-- Task PRs: the body is .agent/pr_body.md (scripts/audit_pr.py reads it). Keep every heading. -->
Task: plan/tasks/PR-NN.md · Track: product | product (infrastructure) · Spike: <docs/bench/spikes/...> | n/a

## Acceptance
<!-- the task file's ## Acceptance block, byte-for-byte (audit_pr.py acceptance_match), results below it -->

## Files touched

## Default decisions exercised

## DEVIATIONS
<!-- present even if empty: every scope change, waived rule, surprise (surprises also go to docs/memory/gotchas.md) -->

## Definition of Done (plan/RULES.md §5)
```
[ ] TDD protocol followed (scripts/tdd status shows red → green → refactor history)
[ ] All task-file Acceptance commands pass locally (paste summary)
[ ] mypy --strict src/ → 0 ; ruff check . && ruff format --check . → clean
[ ] pytest -m "not integration" -q → pass ; coverage delta ≥ 0 (report both)
[ ] scripts/audit_pr.py → PASS (attach output)
[ ] docs/memory/handoff/<branch>.md written ; ROADMAP.md status column updated
[ ] DEVIATIONS present (even if empty) ; LOC within budget (report actual)
[ ] any surprise named in DEVIATIONS has a line in docs/memory/gotchas.md
```

## audit_pr.py
<!-- pasted output -->
