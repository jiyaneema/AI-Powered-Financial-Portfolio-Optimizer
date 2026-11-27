"""Covariance and expected-return estimation (SPEC 2).

Mean-variance optimization is only as good as its two inputs, and the two
inputs fail in different ways:

* The **covariance matrix** is estimable. With T ~ 1,260 daily observations and
  N = 9 assets we have plenty of data, but the sample covariance is still
  ill-conditioned when two assets are near-collinear (SPY and QQQ correlate
  ~0.93). Inverting an ill-conditioned matrix amplifies estimation noise into
  enormous offsetting positions. Ledoit-Wolf shrinkage fixes the conditioning
  by pulling the sample matrix toward a low-parameter target.

* **Expected returns** are not estimable from five years of data. The standard
  error of a sample mean is `sigma / sqrt(T)`; at `sigma = 16%` and five years
  that is about 7%/yr, so the signal-to-noise ratio is below one. And
  mean-variance optimization is maximally sensitive to exactly that input:
  Chopra & Ziemba (1993) measure errors in means as roughly ten times as
  costly as errors in variances, which is why Michaud called the optimizer an
  "error maximizer". Measured on real 2021-2024 data, the naive annualised
  historical mean for BND is **-3.2%/yr**, and a plain historical-mean
  optimizer therefore allocates exactly 0% to investment-grade bonds - an
  obviously wrong portfolio produced by an obviously correct calculation.

The fix for the second problem is structural, not cosmetic: derive expected
returns from the covariance matrix and a market-proxy portfolio by reverse
optimization (Black-Litterman with no views), then blend in only a whisper of
history.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from app.universe import (
    EQUILIBRIUM_BLEND_WEIGHT,
    EXPECTED_RETURN_BOUNDS,
    FloatArray,
    HISTORICAL_MEAN_BOUNDS,
    PRIOR_WEIGHTS,
    SHARPE_TARGET,
    TRADING_DAYS_PER_YEAR,
)


@dataclass(frozen=True, slots=True)
class CovarianceEstimate:
    """Result of the shrinkage estimator.

    Attributes:
        sigma: Annualised shrunk covariance matrix, the matrix the optimizer
            actually uses.
        sample: Annualised sample covariance, kept for diagnostics.
        correlation: Correlation matrix implied by `sigma`.
        shrinkage: Shrinkage intensity in [0, 1]. 0 means the sample matrix was
            already well behaved; 1 means it was discarded entirely.
        observations: Number of daily return observations behind the estimate.
    """

    sigma: FloatArray
    sample: FloatArray
    correlation: FloatArray
    shrinkage: float
    observations: int


@dataclass(frozen=True, slots=True)
class ReturnEstimate:
    """Result of the reverse-optimization expected-return step.

    Attributes:
        mu: Final expected annual total returns used by the optimizer.
        pi: Implied equilibrium *excess* returns of the prior portfolio.
        mu_equilibrium: `risk_free_rate + pi`, the pure equilibrium view.
        mu_historical: Winsorised annualised historical means.
        delta: Implied risk-aversion scalar that calibrates `pi`.
        prior_volatility: Annualised volatility of the prior portfolio.
    """

    mu: FloatArray
    pi: FloatArray
    mu_equilibrium: FloatArray
    mu_historical: FloatArray
    delta: float
    prior_volatility: float


def daily_returns(prices: pd.DataFrame) -> pd.DataFrame:
    """Compute simple daily returns from a price matrix.

    Simple (arithmetic) returns are used rather than log returns because the
    portfolio return is a linear function of simple asset returns, which is
    precisely the assumption `w' mu` and `w' Sigma w` encode.

    Args:
        prices: Daily closes, one column per ticker.

    Returns:
        Daily simple returns with the first (undefined) row dropped.
    """
    return prices.pct_change().dropna(how="any")


def ledoit_wolf_covariance(returns: pd.DataFrame) -> CovarianceEstimate:
    """Estimate an annualised covariance matrix by Ledoit-Wolf shrinkage.

    The estimator (Ledoit & Wolf, 2004, *Honey, I Shrunk the Sample Covariance
    Matrix*) is a convex combination of two bad estimators that is better than
    either. The sample covariance `S` is unbiased but high-variance and
    ill-conditioned. The constant-correlation target `F` assumes every pair of
    assets shares the same correlation `r_bar`, so it has only N + 1 free
    parameters: heavily biased, but very low variance and always well
    conditioned. The optimal mixing weight trades the two off analytically:

        F_ij      = r_bar * sqrt(S_ii * S_jj),  F_ii = S_ii
        pi_hat    = sum of asymptotic variances of the entries of S
        gamma_hat = ||S - F||^2_F
        shrinkage = clamp(pi_hat / gamma_hat / T, 0, 1)
        Sigma_d   = shrinkage * F + (1 - shrinkage) * S

    Per SPEC 2.1 the `rho_hat` term of the full Ledoit-Wolf ratio (the
    covariance between the estimation errors of `S` and `F`) is omitted, which
    makes the intensity slightly conservative - it shrinks a little harder than
    the theoretical optimum. That bias is in the safe direction: it costs a
    little efficiency and buys conditioning.

    Why this matters here concretely: SPY and QQQ correlate ~0.93 by
    construction of the universe. Without shrinkage, `Sigma^-1` reads that pair
    as nearly redundant and the optimizer happily takes a large long/short-ish
    spread between them on the strength of a third-decimal-place difference in
    estimated covariance. Shrinkage removes that false precision.

    Args:
        returns: Daily simple returns, T rows by N columns.

    Returns:
        The annualised shrunk covariance, its inputs and the intensity used.

    Raises:
        ValueError: If `returns` has fewer rows than columns, in which case the
            sample covariance is singular and shrinkage cannot rescue it.
    """
    observations, n_assets = returns.shape
    if observations <= n_assets:
        raise ValueError(
            f"need more observations than assets, got T={observations} N={n_assets}"
        )

    demeaned = returns.to_numpy(dtype=np.float64)
    demeaned = demeaned - demeaned.mean(axis=0)
    sample = (demeaned.T @ demeaned) / observations

    variances = np.diag(sample)
    volatilities = np.sqrt(variances)
    outer_vol = np.outer(volatilities, volatilities)
    correlations = sample / outer_vol
    off_diagonal = ~np.eye(n_assets, dtype=bool)
    mean_correlation = float(correlations[off_diagonal].mean())

    target = mean_correlation * outer_vol
    np.fill_diagonal(target, variances)

    squared = demeaned**2
    asymptotic_variances = (squared.T @ squared) / observations - sample**2
    pi_hat = float(asymptotic_variances.sum())
    gamma_hat = float(((sample - target) ** 2).sum())

    intensity = 0.0
    if gamma_hat > 0.0:
        intensity = float(np.clip(pi_hat / gamma_hat / observations, 0.0, 1.0))

    shrunk = intensity * target + (1.0 - intensity) * sample
    sigma = shrunk * TRADING_DAYS_PER_YEAR
    return CovarianceEstimate(
        sigma=sigma,
        sample=sample * TRADING_DAYS_PER_YEAR,
        correlation=correlation_from_covariance(sigma),
        shrinkage=intensity,
        observations=int(observations),
    )


def correlation_from_covariance(sigma: FloatArray) -> FloatArray:
    """Convert a covariance matrix to a correlation matrix.

    Args:
        sigma: Covariance matrix.

    Returns:
        The correlation matrix, numerically clipped to [-1, 1] with an exact
        unit diagonal so the heatmap never shows 1.0000000002.
    """
    volatilities = np.sqrt(np.diag(sigma))
    correlation = np.clip(sigma / np.outer(volatilities, volatilities), -1.0, 1.0)
    np.fill_diagonal(correlation, 1.0)
    return correlation


def equilibrium_excess_returns(
    sigma: FloatArray, prior_weights: FloatArray = PRIOR_WEIGHTS
) -> tuple[FloatArray, float, float]:
    """Reverse-optimize a prior portfolio into implied excess returns.

    This inverts the usual question. Instead of asking "given expected returns,
    what is the optimal portfolio?", it asks "given that the market holds this
    portfolio, what expected returns must it believe?":

        sigma_prior = sqrt(w' Sigma w)
        delta       = SR_target / sigma_prior
        pi          = delta * Sigma @ w

    `delta` is the representative investor's risk aversion, calibrated so the
    prior portfolio earns a Sharpe ratio of `SR_target` (0.40, close to the
    long-run realised Sharpe of a global 60/40). The construction has a
    property no statistical estimator has: it **cannot** produce corner
    solutions. Optimizing with `mu = pi` and only the budget constraint
    recovers `w` exactly, because `Sigma^-1 pi = delta * w`. Every departure
    from the prior in the final portfolio is therefore attributable to a
    constraint or to the historical blend - never to estimation noise in the
    means.

    Args:
        sigma: Annualised covariance matrix.
        prior_weights: Market-proxy portfolio weights, summing to 1.

    Returns:
        A `(pi, delta, prior_volatility)` triple.

    Raises:
        ValueError: If the prior portfolio has zero volatility, which would
            make `delta` undefined.
    """
    prior_variance = float(prior_weights @ sigma @ prior_weights)
    if prior_variance <= 0.0:
        raise ValueError("the prior portfolio has non-positive variance")
    prior_volatility = float(np.sqrt(prior_variance))
    delta = SHARPE_TARGET / prior_volatility
    return delta * (sigma @ prior_weights), delta, prior_volatility


def expected_returns(
    sigma: FloatArray, returns: pd.DataFrame, risk_free_rate: float
) -> ReturnEstimate:
    """Blend equilibrium and historical expected returns (SPEC 2.2).

    The equilibrium leg carries the structure; history gets a 25% vote so the
    portfolio is not completely indifferent to what actually happened, and that
    vote is winsorised to [-5%, +15%] first so a single violent sample period
    cannot dominate. The blend is then clamped to [0%, 15%]:

        mu_hist  = clip(annualised historical mean, -0.05, +0.15)
        mu_final = clip(0.75 * (r_f + pi) + 0.25 * mu_hist, 0.0, 0.15)

    The lower clamp at zero deserves a note, because it is an opinion rather
    than a derivation: it asserts that no asset in this universe has a negative
    *expected* return looking forward, even where the realised five-year mean
    was negative. For long-only mandates that is the honest prior - a negative
    expected return would mean the asset should be shorted, and a long-only
    optimizer cannot act on it anyway.

    Args:
        sigma: Annualised shrunk covariance matrix.
        returns: Daily simple returns used for the historical leg.
        risk_free_rate: Annual risk-free rate, added to `pi` to get totals.

    Returns:
        The final expected returns together with every intermediate leg, so a
        reviewer can see exactly how much of the answer is equilibrium and how
        much is history.
    """
    pi, delta, prior_volatility = equilibrium_excess_returns(sigma)
    mu_equilibrium = risk_free_rate + pi

    raw_historical = returns.mean(axis=0).to_numpy(dtype=np.float64)
    mu_historical = np.clip(
        raw_historical * TRADING_DAYS_PER_YEAR, *HISTORICAL_MEAN_BOUNDS
    )

    blended = (
        EQUILIBRIUM_BLEND_WEIGHT * mu_equilibrium
        + (1.0 - EQUILIBRIUM_BLEND_WEIGHT) * mu_historical
    )
    return ReturnEstimate(
        mu=np.clip(blended, *EXPECTED_RETURN_BOUNDS),
        pi=pi,
        mu_equilibrium=mu_equilibrium,
        mu_historical=mu_historical,
        delta=delta,
        prior_volatility=prior_volatility,
    )
