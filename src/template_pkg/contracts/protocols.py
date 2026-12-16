"""A minimal example contract: one record type and one protocol.

Replace these with your project's real seam during the first milestone (FILL: your core
types). Keep the rules: pure data and Protocol definitions only, no business logic, and no
import from any other package of this library.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Protocol, runtime_checkable


@dataclass(frozen=True)
class Example:
    """One unit of data the library decides on.

    `ts` is the event time (timezone-aware UTC in real data): the temporal split key
    (data/README.md §Splits). `source` is the label provenance (`human`, `llm-judge`,
    `feedback`, ...): it rides on every metric computed from this example.
    """

    id: str
    features: Mapping[str, float]
    ts: float
    label: bool | None = None
    source: str = "unlabelled"
    meta: Mapping[str, str] = field(default_factory=dict)


@runtime_checkable
class Predictor(Protocol):
    """Anything that turns examples into calibrated probabilities in [0, 1].

    A raw model score is not a probability; a Predictor returns calibrated output.
    """

    def fit(self, examples: Sequence[Example]) -> None: ...

    def predict_proba(self, examples: Sequence[Example]) -> list[float]: ...
