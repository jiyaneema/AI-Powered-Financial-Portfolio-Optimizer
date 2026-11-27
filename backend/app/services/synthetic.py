"""Deterministic synthetic price generator - the last market-data tier.

This is the only tier that is not real data, so it is the one the response must
shout about. Its job is not to be pretty: it is to keep the *shape* of the
problem intact when there is no internet and no snapshot, so that the frontier,
the correlation heatmap and the shrinkage intensity still behave like the real
thing instead of degenerating into nine uncorrelated random walks.

Construction is a three-factor model - broad equity, interest rates and
gold/inflation - plus idiosyncratic noise. Loadings are chosen so the implied
annualised volatilities and correlations land near their five-year realised
values (SPY ~15.6%, BND ~5.6%, TLT ~16.5%; corr(SPY, QQQ) ~0.92,
corr(SPY, TLT) slightly negative, corr(BND, TLT) ~0.86).
"""

from __future__ import annotations

from typing import Final

import numpy as np
import pandas as pd

from app.universe import FloatArray, TICKERS, TRADING_DAYS_PER_YEAR

#: Fixed seed: identical synthetic prices on every run, in every process.
SYNTHETIC_SEED: Final[int] = 20_240_101
_START_PRICE: Final[float] = 100.0

#: Annualised volatility of the three common factors.
_FACTOR_VOLS: Final[FloatArray] = np.array([0.155, 0.050, 0.130])

#: Factor loadings in canonical ticker order: (equity, rates, gold).
#: The rates column is positive for bonds and negative for equities, which is
#: what produces the low/negative stock-bond cell that makes minimum-variance
#: optimisation non-trivial.
_LOADINGS: Final[FloatArray] = np.array(
    [
        [1.00, -0.15, 0.00],  # SPY
        [1.15, -0.25, 0.00],  # QQQ
        [1.15, -0.10, 0.00],  # IWM
        [0.90, -0.10, 0.05],  # EFA
        [1.00, -0.05, 0.10],  # EEM
        [0.08, 1.00, 0.05],  # BND
        [0.00, 3.13, 0.05],  # TLT
        [0.05, 0.30, 1.00],  # GLD
        [0.95, 0.45, 0.05],  # VNQ
    ]
)

#: Annualised idiosyncratic volatility per asset.
_IDIO_VOLS: Final[FloatArray] = np.array(
    [0.020, 0.070, 0.070, 0.050, 0.090, 0.020, 0.050, 0.050, 0.100]
)

#: Annualised arithmetic drift per asset, in the neighbourhood of long-run
#: realised returns for each asset class.
_DRIFTS: Final[FloatArray] = np.array(
    [0.095, 0.115, 0.075, 0.065, 0.055, 0.025, 0.015, 0.055, 0.060]
)


def synthetic_covariance() -> FloatArray:
    """Return the annualised covariance implied by the factor model.

    Exposed for tests: it is the ground truth the generated sample path should
    converge to, so a sanity check can compare the two without re-deriving the
    loadings.

    Returns:
        A 9x9 annualised covariance matrix in canonical ticker order.
    """
    factor_cov = np.diag(_FACTOR_VOLS**2)
    return _LOADINGS @ factor_cov @ _LOADINGS.T + np.diag(_IDIO_VOLS**2)


def synthetic_prices(lookback_years: int, end: pd.Timestamp | None = None) -> pd.DataFrame:
    """Generate a deterministic synthetic price history.

    Args:
        lookback_years: Years of daily history to generate.
        end: Last date in the series. Defaults to today, so the window the
            response reports always looks current.

    Returns:
        DataFrame indexed by business day with one float column per ticker in
        canonical order, starting at 100.0 for every asset.
    """
    n_days = int(lookback_years * TRADING_DAYS_PER_YEAR)
    today = pd.Timestamp.now(tz="UTC").tz_localize(None)
    last = (today if end is None else end).normalize()
    index = pd.bdate_range(end=last, periods=n_days, name="date")

    rng = np.random.default_rng(SYNTHETIC_SEED)
    daily_factor_vols = _FACTOR_VOLS / np.sqrt(TRADING_DAYS_PER_YEAR)
    daily_idio_vols = _IDIO_VOLS / np.sqrt(TRADING_DAYS_PER_YEAR)

    factors = rng.standard_normal((n_days, _LOADINGS.shape[1])) * daily_factor_vols
    idio = rng.standard_normal((n_days, len(TICKERS))) * daily_idio_vols

    # Ito correction, so the *arithmetic* annual mean matches `_DRIFTS`.
    variances = np.diag(synthetic_covariance())
    log_drift = (_DRIFTS - 0.5 * variances) / TRADING_DAYS_PER_YEAR

    log_returns = log_drift + factors @ _LOADINGS.T + idio
    prices = _START_PRICE * np.exp(np.cumsum(log_returns, axis=0))
    return pd.DataFrame(prices, index=index, columns=list(TICKERS), dtype="float64")
