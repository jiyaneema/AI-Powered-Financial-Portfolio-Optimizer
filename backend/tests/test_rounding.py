"""Rounding guarantees (SPEC 4). Both are contractual.

A note on exactness. `sum(amount) == inputs.amount` is guaranteed **in cents**,
and that is how it is asserted here, because IEEE-754 binary floating point
cannot represent most cent values: `0.01` is not 1/100, so adding nine of them
and expecting a particular double is a test of float associativity, not of the
apportionment. The integer assertion is the real guarantee; the dollar
assertion is made at the only precision dollars have.
"""

from __future__ import annotations

import numpy as np
import pytest

from app.services.rounding import PERCENT_UNITS, allocate_units, round_allocation
from app.universe import N_ASSETS

AWKWARD_AMOUNTS = (10_000.0, 33_333.33, 1.0, 999_999_999.0, 7.77, 0.99, 55_555.55)


def _weight_vectors() -> list[np.ndarray]:
    """Return a spread of weight vectors including sparse and degenerate ones."""
    rng = np.random.default_rng(4_242)
    vectors = [
        np.full(N_ASSETS, 1.0 / N_ASSETS),
        np.array([1.0, *([0.0] * (N_ASSETS - 1))]),
        np.array([0.26, 0.09, 0.05, 0.10, 0.05, 0.25, 0.10, 0.05, 0.05]),
        np.array([1.0 / 3.0, 1.0 / 3.0, 1.0 / 3.0, 0, 0, 0, 0, 0, 0]),
    ]
    for _ in range(40):
        draw = rng.random(N_ASSETS) * (rng.random(N_ASSETS) > 0.3)
        if draw.sum() > 0:
            vectors.append(draw / draw.sum())
    return vectors


@pytest.mark.parametrize("amount", AWKWARD_AMOUNTS)
def test_amounts_sum_to_the_investment_exactly(amount: float) -> None:
    """Given any weights, when rounded, then the cents sum to the amount."""
    expected_cents = round(amount * 100)
    for weights in _weight_vectors():
        rounded = round_allocation(weights, amount)
        assert sum(rounded.cents) == expected_cents
        assert round(sum(rounded.amounts), 2) == amount
        assert all(cents >= 0 for cents in rounded.cents)


def test_percentages_sum_to_one_hundred_exactly() -> None:
    """Given any weights, when rounded, then weight_pct sums to 100.0."""
    for weights in _weight_vectors():
        rounded = round_allocation(weights, 10_000.0)
        assert sum(rounded.percent_units) == PERCENT_UNITS
        assert sum(rounded.weight_pct) == 100.0


def test_apportionment_is_deterministic() -> None:
    """Given identical inputs, when apportioned twice, then results are identical.

    The tiebreak is a total order, so the last cent always lands in the same
    place. Without that, two identical requests could differ by a penny and the
    demo would look unreproducible.
    """
    weights = np.full(N_ASSETS, 1.0 / N_ASSETS)
    first = round_allocation(weights, 1_000.01)
    second = round_allocation(weights, 1_000.01)
    assert first == second


def test_equal_weights_distribute_the_remainder_by_ticker_order() -> None:
    """Given a tie on remainders, when broken, then ticker order decides.

    100 units across 9 equal weights leaves a remainder of 1 after flooring to
    11 each; every remainder and weight is identical, so the tiebreak falls
    through to the alphabetically first ticker, BND.
    """
    units = allocate_units(np.full(N_ASSETS, 1.0 / N_ASSETS), 100)
    assert sum(units) == 100
    assert units == (11, 11, 11, 11, 11, 12, 11, 11, 11)


def test_zero_weights_receive_nothing() -> None:
    """Given a zeroed holding, when rounded, then it gets no money."""
    weights = np.array([0.5, 0.5, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0])
    rounded = round_allocation(weights, 1_234.56)
    assert rounded.cents[2:] == (0,) * 7
    assert sum(rounded.cents) == 123_456
