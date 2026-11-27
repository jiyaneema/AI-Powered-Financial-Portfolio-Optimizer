"""The universe and mandate tables are the contract every module reads."""

from __future__ import annotations

import pytest

from app.services.optimizer import check_feasibility
from app.services.problem import mandate_feasible, resolve_problem
from app.universe import (
    ALTS_TICKERS,
    BONDS_TICKERS,
    EQUITY_TICKERS,
    MAX_TIME_HORIZON,
    MIN_TIME_HORIZON,
    PRIOR_WEIGHTS,
    RISK_PROFILES,
    STATIC_FALLBACK_WEIGHTS,
    TICKERS,
    horizon_tilt,
)


def test_prior_weights_sum_to_one() -> None:
    """Given the market prior, when summed, then it is a full portfolio."""
    assert PRIOR_WEIGHTS.sum() == pytest.approx(1.0, abs=1e-12)
    assert PRIOR_WEIGHTS.min() > 0.0


def test_sleeves_partition_the_universe() -> None:
    """Given the three sleeves, when unioned, then they cover every ticker once."""
    sleeves = EQUITY_TICKERS | BONDS_TICKERS | ALTS_TICKERS
    assert sleeves == set(TICKERS)
    total = len(EQUITY_TICKERS) + len(BONDS_TICKERS) + len(ALTS_TICKERS)
    assert total == len(TICKERS)


def test_tickers_are_unique_and_ordered() -> None:
    """Given the canonical order, when inspected, then it has no duplicates."""
    assert len(set(TICKERS)) == len(TICKERS)
    assert TICKERS[0] == "SPY"


@pytest.mark.parametrize("horizon", range(MIN_TIME_HORIZON, MAX_TIME_HORIZON + 1))
def test_every_horizon_has_a_bucket(horizon: int) -> None:
    """Given any legal horizon, when bucketed, then exactly one tilt applies."""
    tilt = horizon_tilt(horizon)
    assert tilt.min_years <= horizon <= tilt.max_years


def test_horizon_outside_the_range_is_rejected() -> None:
    """Given an illegal horizon, when bucketed, then it raises."""
    with pytest.raises(ValueError, match="outside every horizon bucket"):
        horizon_tilt(MAX_TIME_HORIZON + 1)


def test_startup_self_test_finds_no_infeasible_mandate() -> None:
    """Given all 3 x 50 mandates, when checked, then every one is feasible."""
    assert check_feasibility() == ()


@pytest.mark.parametrize("profile", sorted(RISK_PROFILES))
def test_tilted_bands_never_invert(profile: str) -> None:
    """Given every horizon, when tilted, then floor stays at or below cap."""
    for horizon in range(MIN_TIME_HORIZON, MAX_TIME_HORIZON + 1):
        resolved = resolve_problem(profile, horizon)
        assert resolved.equity_floor <= resolved.equity_cap
        assert 0.0 <= resolved.equity_floor <= 1.0
        assert 0.0 <= resolved.equity_cap <= 1.0
        assert mandate_feasible(resolved)


@pytest.mark.parametrize("profile", sorted(RISK_PROFILES))
def test_static_fallback_respects_its_own_profile(profile: str) -> None:
    """Given a fallback row, when checked, then it satisfies the baseline bounds.

    Rung 3 of the ladder must never substitute a portfolio that breaks the
    mandate it is standing in for.
    """
    weights = STATIC_FALLBACK_WEIGHTS[profile]
    bounds = RISK_PROFILES[profile]
    equity = sum(
        float(weight)
        for ticker, weight in zip(TICKERS, weights, strict=True)
        if ticker in EQUITY_TICKERS
    )
    alts = sum(
        float(weight)
        for ticker, weight in zip(TICKERS, weights, strict=True)
        if ticker in ALTS_TICKERS
    )
    assert weights.sum() == pytest.approx(1.0, abs=1e-12)
    assert weights.min() >= 0.0
    assert weights.max() <= bounds.per_asset_max + 1e-12
    assert bounds.equity_floor - 1e-12 <= equity <= bounds.equity_cap + 1e-12
    assert alts <= 0.15 + 1e-12
