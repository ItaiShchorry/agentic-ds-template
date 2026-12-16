# contracts/ — frozen public contracts

## Purpose
Types and protocols every other package imports (`protocols.py`). This package imports from
nothing downstream. The template ships one example record (`Example`) and one protocol
(`Predictor`); replace them with your project's seam in the first milestone.
<!-- FILL: the real contract files and what each one fixes. -->

## Invariants
- FROZEN once merged: touched only on a `contract-change/<topic>` branch with the decider's
  explicit, logged approval (plan/RULES.md §2). The Claude Code hook
  (`scripts/claude_hooks.py guard-contracts`) blocks edits here on any other branch, and
  `scripts/audit_pr.py` `frozen_zone` fails such a diff.
- Pure data, Protocol definitions and error classes only — no business logic.
- A field that looks unused may be RESERVED for a later milestone: do not remove it.

## How to add a thing here
You almost certainly should not, on this branch. If a task needs a new field or type: stop,
open a `contract-change/<topic>` branch and follow `.claude/skills/contract-change/SKILL.md`
(impact scan, CONTRACT-CHANGE PR template, migration note).

## Traps
- Widening a Literal or adding an optional field is still a contract change: every
  consumer's exhaustiveness assumptions can break silently.
- If you are here on a normal branch, reread the task file: the field you need probably
  exists under a name you have not grepped for yet.

## Definition of done for this package
Any merged change: on a contract-change/ branch; impact scan attached to the PR; every call
site updated in the same PR; migration note in the branch's decisions file; the decider's
approval logged before merge.
