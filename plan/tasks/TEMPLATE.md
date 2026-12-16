# PR-NN — <slug>
Phase <0|P|S> · Depends: <PR-NN, ... | —> · LOC budget: <n> (src <a> / tests <b>) · Milestone M<n>,
wave <w> · E-ids: <E1, ... | —>
**<One sentence: the observable behaviour this PR adds.>**

## Why
<The evidence that this is worth building, with links.>
Spike: docs/bench/spikes/<date>-<commit8>-<id>.md → promote
<!-- or, for infrastructure or correctness work, exempt from the spike rule: -->
<!-- Track: product (infrastructure) -->
Build vs adopt: <candidate libraries / published methods, with links> → <adopt X | build, because ...>

## Read before starting
plan/RULES.md · this file · <plan/CONVENTIONS.md §... only if its tables are used> · Code:
- <src/{{PACKAGE}}/... (which functions, which lines)>
- <tests/... (fixtures to reuse)>
<!-- Total ≤ ~1,200 lines. Never "read the plan". -->

## Goal
<≤ 3 sentences.>

## Deliverables
### §A `<src/{{PACKAGE}}/module.py>`: `<function or class>`
<Exact signature, behaviour, constants. Reference contracts by path; never restate them.>

## Touches
create: <path> · <path>
modify: <path>
test:   <tests/...>

## Tests first (red)
| test | given | when | then |
|---|---|---|---|
| `test_<behaviour>` | | | |

## Implementation notes (green)
<Hints, not code. The order of slices if it matters.>

## Worked example
<Required for anything algorithmic: hand-computed numbers the tests will pin. Arithmetic shown.>

## Traps
- <What a reasonable implementer gets wrong here.>

## Out of scope
- <What this PR must not do, and which PR does it.>

## Default decisions
- D1: <a choice the coder may need to make, and the default to take>. Log any other choice in
  `docs/memory/decisions/<branch>.md` as `- PR-NN: ...`.

## Acceptance
```
pytest -m "not integration" -q
mypy --strict src/
ruff check . && ruff format --check .
python scripts/audit_pr.py
```
<!-- Copied byte-for-byte into the PR body; audit_pr.py `acceptance_match` checks it. -->

## Wrap-up
`scripts/tdd docs` → `docs/memory/handoff/<branch>.md`, the ROADMAP status column, DEVIATIONS.
