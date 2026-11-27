"""Portfolio metric definitions (SPEC 5).

One module owns every metric formula, and both the optimizer and the analytics
layer call it. That is deliberate: SPEC 3.4 requires metrics to be
**recomputed** from the cleaned weights, and the only way to be sure the
displayed Sharpe ratio belongs to the displayed portfolio is for there to be a
single function that can produce it.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from app.universe import FloatArray


@dataclass(frozen=True, slots=True)
class MarketModel:
    """The estimated market: second moments, first moments and the cash rate.

    Attributes:
        sigma: Annualised covariance matrix in canonical ticker order.
        mu: Expected annual total returns in canonical ticker order.
        risk_free_rate: Annual risk-free rate used for excess returns.
    """

    sigma: FloatArray
    mu: FloatArray
    risk_free_rate: float


@dataclass(frozen=True, slots=True)
class PortfolioMetrics:
    """Every statistic the API reports for one set of weights.

    Attributes:
        expected_annual_return: `w' mu`.
        annual_volatility: `sqrt(w' Sigma w)`.
        sharpe_ratio: `(expected_annual_return - r_f) / annual_volatility`.
        diversification_score: Choueifaty diversification ratio rescaled to
            [0, 1): the fraction of weighted-average volatility that
            diversification removed.
        effective_holdings: `1 / sum(w_i^2)`, read as "equivalent to N
            equal-weight positions".
        risk_contribution: Per-asset share of portfolio **variance**, summing
            to exactly 1.0.
    """

    expected_annual_return: float
    annual_volatility: float
    sharpe_ratio: float
    diversification_score: float
    effective_holdings: float
    risk_contribution: FloatArray


def portfolio_volatility(weights: FloatArray, sigma: FloatArray) -> float:
    """Return the annualised volatility of a portfolio.

    Args:
        weights: Portfolio weights.
        sigma: Annualised covariance matrix.

    Returns:
        `sqrt(w' Sigma w)`, floored at zero to absorb the tiny negative
        variances that finite precision can produce near a boundary.
    """
    return float(np.sqrt(max(float(weights @ sigma @ weights), 0.0)))


def portfolio_return(weights: FloatArray, mu: FloatArray) -> float:
    """Return the expected annual return of a portfolio.

    Args:
        weights: Portfolio weights.
        mu: Expected annual total returns.

    Returns:
        `w' mu`.
    """
    return float(weights @ mu)


def compute_metrics(weights: FloatArray, model: MarketModel) -> PortfolioMetrics:
    """Compute every reported metric for one set of weights.

    Args:
        weights: Portfolio weights, expected to sum to 1.
        model: The estimated market model.

    Returns:
        The full metric set. Degenerate inputs (zero volatility, zero weights)
        produce zeros rather than NaN, because the response sanitizer treats a
        non-finite value as a hard failure.
    """
    volatility = portfolio_volatility(weights, model.sigma)
    expected = portfolio_return(weights, model.mu)

    sharpe = 0.0
    if volatility > 0.0:
        sharpe = (expected - model.risk_free_rate) / volatility

    asset_volatilities = np.sqrt(np.diag(model.sigma))
    weighted_average_volatility = float(np.abs(weights) @ asset_volatilities)
    diversification = 0.0
    if weighted_average_volatility > 0.0:
        diversification = 1.0 - volatility / weighted_average_volatility

    sum_squared = float(weights @ weights)
    effective = 1.0 / sum_squared if sum_squared > 0.0 else 0.0

    contribution = np.zeros_like(weights)
    if volatility > 0.0:
        contribution = weights * (model.sigma @ weights) / volatility**2

    return PortfolioMetrics(
        expected_annual_return=expected,
        annual_volatility=volatility,
        sharpe_ratio=sharpe,
        diversification_score=diversification,
        effective_holdings=effective,
        risk_contribution=contribution,
    )


def max_drawdown(values: FloatArray) -> float:
    """Compute the worst peak-to-trough decline of a value series.

    Args:
        values: Portfolio values in chronological order.

    Returns:
        The maximum drawdown as a **signed** fraction, e.g. `-0.234` for a
        23.4% decline, and `0.0` for a series that never fell below its
        running peak.
    """
    if values.size == 0:
        return 0.0
    running_peak = np.maximum.accumulate(values)
    safe_peak = np.where(running_peak > 0.0, running_peak, 1.0)
    return float(np.min(values / safe_peak - 1.0))
