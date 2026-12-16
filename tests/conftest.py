"""Shared fixtures. Tests use absolute imports only; tests/ is not a package.

A conftest change makes the hooks run the full suite (scripts/test_select.py), so keep this
file small and put helpers in plain modules beside the tests that use them.
"""

from __future__ import annotations

import random

import pytest

from template_pkg.contracts import Example

SEED = 1337  # plan/RULES.md §3: one global seed


@pytest.fixture
def rng() -> random.Random:
    """A seeded generator; never use the global `random` state in a test."""
    return random.Random(SEED)


@pytest.fixture
def examples(rng: random.Random) -> list[Example]:
    """Twenty labelled examples in time order, separable on feature `x` by construction."""
    out = []
    for i in range(20):
        label = i % 2 == 0
        x = (0.7 if label else 0.3) + rng.uniform(-0.1, 0.1)
        out.append(Example(id=f"e{i}", features={"x": x}, ts=float(i), label=label, source="human"))
    return out
