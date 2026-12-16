"""Frozen contracts: the types and protocols every other package builds on.

FROZEN once merged. Change them only on a `contract-change/<topic>` branch
(.claude/skills/contract-change/SKILL.md, plan/RULES.md §2).
"""

from template_pkg.contracts.protocols import Example, Predictor

__all__ = ["Example", "Predictor"]
