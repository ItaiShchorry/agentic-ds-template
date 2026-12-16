# src/template_pkg/ — the library

## Purpose
The library {{PROJECT_NAME}} ships. Everything importable from `template_pkg` is
consumer-facing; scratch analysis lives in `tmp/` (research track), never here.
<!-- FILL: one paragraph: what the library decides, for whom, and its core seam. -->

## Map
- `contracts/` — frozen types and protocols (see its CLAUDE.md). Imports nothing downstream.
- `evaluation/` — metrics, reports, the sealed-read protocol (see its CLAUDE.md).
<!-- FILL: one line per package as milestones add them (components/, pipeline/, ...). -->

## Invariants
- Code lands only through a task file and the TDD protocol (plan/RULES.md §6).
- A quality feature lands only after a spike with a `promote` verdict (plan/SPLIT_GUIDE.md).
- `mypy --strict src/` stays at zero errors; no `type: ignore`, no `Any` to get green.
- Error messages follow plan/CONVENTIONS.md §Errors.

## Definition of done for this package
New subpackage: its own CLAUDE.md (purpose, invariants, how to add a thing, traps, DoD),
a line in the Map above, and a line in the root CLAUDE.md map.
