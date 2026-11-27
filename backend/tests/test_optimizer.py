"""Optimizer tests: the mandate is enforced and the metrics are honest."""

from __future__ import annotations

import numpy as np
import pytest

from app.services.metrics import MarketModel, compute_metrics
from app.services.optimizer import cleanup_weights, optimize
from app.services.problem import (
    PortfolioProblem,
    resolve_problem,
    weights_feasible,
)
from app.universe import (
    ALTS_INDICES,
    EQUITY_INDICES,
    MIN_WEIGHT,
    N_ASSETS,
    RiskTolerance,
)

PROFILES: tuple[RiskTolerance, ...] = ("low", "medium", "high")
HORIZONS = (1, 3, 5, 10, 20, 35, 50)


def _sleeve(weights: np.ndarray, indices: tuple[int, ...]) -> float:
    """Return the combined weight of one sleeve."""
    return float(np.sum(weights[list(indices)]))


def _assert_inside_mandate(weights: np.ndarray, problem: PortfolioProblem) -> None:
    """Assert a weight vector satisfies every bound of a mandate."""
    tolerance = 1e-9
    assert weights.min() >= -tolerance
    assert float(weights.sum()) == pytest.approx(1.0, abs=tolerance)
    assert weights.max() <= problem.per_asset_max + 1e-7
    equity = _sleeve(weights, EQUITY_INDICES)
    assert equity >= problem.equity_floor - 1e-7
    assert equity <= problem.equity_cap + 1e-7
    assert _sleeve(weights, ALTS_INDICES) <= problem.alts_cap + 1e-7
    assert weights_feasible(weights, problem)


@pytest.mark.parametrize("profile", PROFILES)
@pytest.mark.parametrize("horizon", HORIZONS)
def test_solution_respects_every_bound(
    profile: RiskTolerance, horizon: int, market: MarketModel
) -> None:
    """Given any mandate, when solved, then no bound is violated."""
    problem = resolve_problem(profile, horizon)
    result = optimize(problem, market)
    _assert_inside_mandate(result.weights, problem)


@pytest.mark.parametrize("profile", PROFILES)
def test_risk_contributions_sum_to_one(profile: RiskTolerance, market: MarketModel) -> None:
    """Given a solved portfolio, when decomposed, then variance shares sum to 1."""
    result = optimize(resolve_problem(profile, 10), market)
    assert float(result.metrics.risk_contribution.sum()) == pytest.approx(1.0, abs=1e-9)


@pytest.mark.parametrize("profile", PROFILES)
def test_metrics_are_recomputed_from_the_cleaned_weights(
    profile: RiskTolerance, market: MarketModel
) -> None:
    """Given cleanup, when metrics are read, then they match the final weights.

    SPEC 3.4 step 4. Skipping it would mean the displayed Sharpe ratio belongs
    to a portfolio that is not the one displayed, which is precisely the
    dishonesty this rebuild exists to remove.
    """
    result = optimize(resolve_problem(profile, 10), market)
    recomputed = compute_metrics(result.weights, market)
    assert result.metrics.annual_volatility == pytest.approx(
        recomputed.annual_volatility, rel=1e-12
    )
    assert result.metrics.sharpe_ratio == pytest.approx(
        recomputed.sharpe_ratio, rel=1e-12
    )
    assert result.metrics.expected_annual_return == pytest.approx(
        recomputed.expected_annual_return, rel=1e-12
    )


def test_profiles_are_materially_different_and_ordered_by_risk(
    market: MarketModel,
) -> None:
    """Given the three profiles, when solved, then volatility increases."""
    solved = {
        profile: optimize(resolve_problem(profile, 10), market) for profile in PROFILES
    }
    volatilities = [solved[profile].metrics.annual_volatility for profile in PROFILES]
    assert volatilities[0] < volatilities[1] < volatilities[2]
    low_to_medium = np.abs(solved["low"].weights - solved["medium"].weights).sum()
    medium_to_high = np.abs(solved["medium"].weights - solved["high"].weights).sum()
    assert low_to_medium > 0.10
    assert medium_to_high > 0.10


@pytest.mark.parametrize(
    ("profile", "horizon"), [("high", 1), ("low", 50), ("high", 50), ("low", 1)]
)
def test_tilt_extremes_still_solve(
    profile: RiskTolerance, horizon: int, market: MarketModel
) -> None:
    """Given the most aggressive tilts, when solved, then clamping keeps it feasible."""
    problem = resolve_problem(profile, horizon)
    result = optimize(problem, market)
    _assert_inside_mandate(result.weights, problem)
    assert result.metrics.annual_volatility > 0.0


def test_volatility_budget_binds_for_the_high_profile(market: MarketModel) -> None:
    """Given the high profile, when solved, then volatility sits at or under budget."""
    problem = resolve_problem("high", 10)
    assert problem.vol_cap is not None
    result = optimize(problem, market)
    assert result.metrics.annual_volatility <= problem.vol_cap + 1e-7


def test_cleanup_removes_dust_without_breaking_bounds(market: MarketModel) -> None:
    """Given a dusty solution at a binding cap, when cleaned, then bounds still hold.

    SPY starts exactly on the 40% per-ticker cap and 0.5% of the portfolio is
    dust. Naive renormalisation would scale SPY to 40.2% and breach the cap,
    which is why cleanup re-solves with the dust pinned at zero instead.
    """
    problem = resolve_problem("medium", 10)
    dusty = np.array([0.400, 0.003, 0.0, 0.002, 0.0, 0.400, 0.195, 0.0, 0.0])
    assert float(dusty.sum()) == pytest.approx(1.0, abs=1e-12)
    assert weights_feasible(dusty, problem)

    cleaned = cleanup_weights(dusty, problem, market)
    assert not np.any((cleaned > 0.0) & (cleaned < MIN_WEIGHT))
    _assert_inside_mandate(cleaned, problem)


def test_cleanup_prefers_a_feasible_portfolio_over_a_tidy_one(
    market: MarketModel,
) -> None:
    """Given dust that cannot be removed feasibly, when cleaned, then nothing breaks.

    Zeroing seven of nine holdings would leave two assets sharing 99% of the
    portfolio, which no 40% per-ticker cap can accommodate. Cleanup must give
    up rather than return an illegal portfolio.
    """
    problem = resolve_problem("medium", 10)
    stubborn = np.full(N_ASSETS, 0.002)
    stubborn[0] = 0.40
    stubborn[5] = 1.0 - float(stubborn.sum()) + stubborn[5]
    cleaned = cleanup_weights(stubborn, problem, market)
    assert float(cleaned.sum()) == pytest.approx(1.0, abs=1e-12)
    assert cleaned.min() >= 0.0
    assert np.allclose(cleaned, stubborn, atol=1e-12)


def test_optimizer_is_deterministic(market: MarketModel) -> None:
    """Given the same mandate twice, when solved, then the weights are identical."""
    problem = resolve_problem("medium", 10)
    first = optimize(problem, market)
    second = optimize(problem, market)
    assert np.array_equal(first.weights, second.weights)
