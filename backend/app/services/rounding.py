"""Largest-remainder rounding (SPEC 4).

Rounding each weight independently is the classic way to ship a portfolio whose
dollar amounts do not add up to the money the investor gave you. The largest
remainder method - the same apportionment rule used to turn vote shares into
whole parliamentary seats - distributes the leftover units to the entries with
the largest fractional parts, so the total is exact by construction.

The server is the single source of truth for displayed values: the frontend
renders `weight_pct` and `amount` verbatim and never re-rounds `weight`.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from app.universe import FloatArray, TICKERS

#: Percentages are apportioned on a 1,000-unit basis, i.e. 0.1% granularity.
PERCENT_UNITS = 1_000
_CENTS_PER_UNIT = 100


def allocate_units(weights: FloatArray, total_units: int) -> tuple[int, ...]:
    """Apportion integer units across weights by the largest remainder method.

    The tiebreak is `(remainder desc, weight desc, ticker asc)`, which is a
    total order over a fixed universe. That matters: without a deterministic
    tiebreak, two identical requests could allocate the last cent to different
    holdings, and the demo would look non-reproducible.

    Args:
        weights: Non-negative weights summing to approximately 1, in canonical
            ticker order.
        total_units: Total number of indivisible units to distribute.

    Returns:
        One non-negative integer per weight, summing to exactly `total_units`.
    """
    raw = [float(weight) * total_units for weight in weights]
    floors = [math.floor(value) for value in raw]
    deficit = total_units - sum(floors)
    if deficit > 0:
        order = sorted(
            range(len(raw)),
            key=lambda i: (-(raw[i] - floors[i]), -float(weights[i]), TICKERS[i]),
        )
        for index in order[:deficit]:
            floors[index] += 1
    return tuple(floors)


@dataclass(frozen=True, slots=True)
class RoundedAllocation:
    """Display values for one portfolio, exact by construction.

    Attributes:
        cents: Dollar amount per holding in integer cents, summing to exactly
            `round(amount * 100)`.
        amounts: `cents / 100`, the value rendered by the UI.
        percent_units: Weight per holding in tenths of a percent, summing to
            exactly 1,000.
        weight_pct: `percent_units / 10`, summing to exactly 100.0.
    """

    cents: tuple[int, ...]
    amounts: tuple[float, ...]
    percent_units: tuple[int, ...]
    weight_pct: tuple[float, ...]


def round_allocation(weights: FloatArray, amount: float) -> RoundedAllocation:
    """Produce the exact display values for a portfolio.

    Guarantees, both of which are required tests:

    * `sum(cents) == round(amount * 100)` - the dollar amounts add up to the
      money the investor gave us, to the cent.
    * `sum(weight_pct) == 100.0` - the percentages add up to a whole.

    The cent-level guarantee is stated in cents rather than in dollars because
    IEEE-754 binary floating point cannot represent most cent values exactly;
    `0.01` is not 1/100. The integers are the contract, and `amounts` is their
    faithful rendering.

    Args:
        weights: Portfolio weights in canonical ticker order.
        amount: Total investment in dollars.

    Returns:
        The rounded display values.
    """
    total_cents = round(amount * _CENTS_PER_UNIT)
    cents = allocate_units(weights, total_cents)
    percent_units = allocate_units(weights, PERCENT_UNITS)
    return RoundedAllocation(
        cents=cents,
        amounts=tuple(value / _CENTS_PER_UNIT for value in cents),
        percent_units=percent_units,
        weight_pct=tuple(value / 10.0 for value in percent_units),
    )
