"""The example contract: replace with your own when contracts/ changes (it is frozen)."""

from __future__ import annotations

from collections.abc import Sequence

import pytest

from template_pkg import Example, Predictor


class _Threshold:
    """A toy predictor: a step on feature `x`, a stand-in for a real calibrated model."""

    def fit(self, examples: Sequence[Example]) -> None:
        self.cut = 0.5

    def predict_proba(self, examples: Sequence[Example]) -> list[float]:
        return [1.0 if e.features["x"] > self.cut else 0.0 for e in examples]


def test_a_class_with_fit_and_predict_proba_satisfies_predictor() -> None:
    assert isinstance(_Threshold(), Predictor)


def test_an_object_without_predict_proba_does_not_satisfy_predictor() -> None:
    assert not isinstance(object(), Predictor)


def test_example_is_immutable(examples: list[Example]) -> None:
    with pytest.raises(AttributeError):
        setattr(examples[0], "label", None)


def test_fixture_examples_are_in_time_order(examples: list[Example]) -> None:
    assert [e.ts for e in examples] == sorted(e.ts for e in examples)


def test_toy_predictor_separates_the_fixture(examples: list[Example]) -> None:
    model = _Threshold()
    model.fit(examples)
    probs = model.predict_proba(examples)
    assert all(0.0 <= p <= 1.0 for p in probs)
    assert [p > 0.5 for p in probs] == [e.label for e in examples]
