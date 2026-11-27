"""Estimation tests, including the one property the whole design rests on."""

from __future__ import annotations

import numpy as np
import pytest

from app.services.estimators import (
    correlation_from_covariance,
    daily_returns,
    equilibrium_excess_returns,
    expected_returns,
    ledoit_wolf_covariance,
)
from app.services.metrics import MarketModel
from app.services.optimizer import objective_for
from app.services.problem import (
    PortfolioProblem,
    Program,
    box_bounds,
    mandate_constraints,
    solve,
)
from app.services.synthetic import synthetic_prices
from app.universe import EXPECTED_RETURN_BOUNDS, N_ASSETS, PRIOR_WEIGHTS


@pytest.fixture(scope="module")
def returns() -> "object":
    """Return daily synthetic returns shared by this module."""
    return daily_returns(synthetic_prices(5))


def test_shrinkage_is_a_valid_intensity(returns: object) -> None:
    """Given real-shaped returns, when shrunk, then the intensity is a weight."""
    estimate = ledoit_wolf_covariance(returns)
    assert 0.0 <= estimate.shrinkage <= 1.0
    assert estimate.observations > N_ASSETS


def test_shrunk_covariance_is_symmetric_and_positive_definite(returns: object) -> None:
    """Given the shrunk matrix, when decomposed, then it is invertible.

    This is the whole point of shrinkage: the optimizer inverts this matrix, so
    an indefinite or near-singular estimate is not a cosmetic problem.
    """
    sigma = ledoit_wolf_covariance(returns).sigma
    assert np.allclose(sigma, sigma.T, atol=1e-15)
    assert np.linalg.eigvalsh(sigma).min() > 0.0


def test_shrinkage_improves_conditioning(returns: object) -> None:
    """Given near-collinear assets, when shrunk, then the condition number falls."""
    estimate = ledoit_wolf_covariance(returns)
    assert np.linalg.cond(estimate.sigma) < np.linalg.cond(estimate.sample)


def test_correlation_matrix_is_well_formed(returns: object) -> None:
    """Given a covariance matrix, when converted, then correlations are bounded."""
    correlation = correlation_from_covariance(ledoit_wolf_covariance(returns).sigma)
    assert np.allclose(np.diag(correlation), 1.0, atol=0.0)
    assert correlation.min() >= -1.0
    assert correlation.max() <= 1.0


def test_equilibrium_returns_invert_to_the_prior_analytically(returns: object) -> None:
    """Given pi = delta Sigma w, when inverted, then Sigma^-1 pi is proportional to w.

    The algebraic identity behind the design: reverse optimization cannot
    produce a corner solution, because the implied returns were constructed
    from the prior portfolio in the first place.
    """
    sigma = ledoit_wolf_covariance(returns).sigma
    pi, delta, prior_volatility = equilibrium_excess_returns(sigma)
    recovered = np.linalg.solve(sigma, pi)
    assert np.allclose(recovered / recovered.sum(), PRIOR_WEIGHTS, atol=1e-10)
    assert delta == pytest.approx(0.40 / prior_volatility, rel=1e-12)


def test_optimizing_with_mu_equal_to_pi_recovers_the_prior(returns: object) -> None:
    """Given mu = pi and only the budget constraint, when solved, then w = w_prior.

    SPEC 2.2 calls this a required unit test, and it is the strongest available
    evidence that the expected-return estimator is not quietly producing a
    degenerate portfolio. The solve deliberately starts from equal weight, not
    from the prior, so a passing result cannot be an artefact of the start.
    """
    sigma = ledoit_wolf_covariance(returns).sigma
    pi, _, _ = equilibrium_excess_returns(sigma)
    model = MarketModel(sigma=sigma, mu=pi, risk_free_rate=0.0)
    unconstrained = PortfolioProblem(
        risk_tolerance="medium",
        objective="max_sharpe",
        equity_floor=0.0,
        equity_cap=1.0,
        per_asset_max=1.0,
        alts_cap=1.0,
        vol_cap=None,
        horizon_bucket="medium",
    )
    program = Program(
        objective=objective_for(unconstrained, model),
        bounds=box_bounds(unconstrained),
        constraints=(mandate_constraints(unconstrained)[0],),
    )
    weights = solve(program, np.full(N_ASSETS, 1.0 / N_ASSETS))
    assert weights is not None
    assert np.allclose(weights, PRIOR_WEIGHTS, atol=1e-4)


def test_expected_returns_are_clamped_and_blended(returns: object) -> None:
    """Given the blend, when clamped, then every mean is inside the stated band."""
    sigma = ledoit_wolf_covariance(returns).sigma
    estimate = expected_returns(sigma, returns, 0.0425)
    low, high = EXPECTED_RETURN_BOUNDS
    assert estimate.mu.min() >= low
    assert estimate.mu.max() <= high
    historical_low, historical_high = -0.05, 0.15
    assert estimate.mu_historical.min() >= historical_low
    assert estimate.mu_historical.max() <= historical_high


def test_bonds_keep_a_positive_expected_return(returns: object) -> None:
    """Given a bond with a negative realised mean, when blended, then mu stays >= 0.

    On real 2021-2024 data the annualised historical mean for BND was -3.2%,
    which drives a naive optimizer to a 0% bond weight. Reverse optimization
    is the structural fix, and this test pins the behaviour that motivated it.
    """
    sigma = ledoit_wolf_covariance(returns).sigma
    estimate = expected_returns(sigma, returns, 0.0425)
    assert estimate.mu.min() >= 0.0
    assert estimate.pi.min() > -1.0


def test_too_few_observations_is_rejected() -> None:
    """Given fewer rows than assets, when estimating, then it raises."""
    short = daily_returns(synthetic_prices(5)).iloc[: N_ASSETS - 1]
    with pytest.raises(ValueError, match="more observations than assets"):
        ledoit_wolf_covariance(short)
