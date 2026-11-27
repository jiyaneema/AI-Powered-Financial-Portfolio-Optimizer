"""Fixed investable universe, sleeve definitions and the mandate tables.

This module is the single place in the codebase where tickers, prior weights,
risk-profile bounds and horizon tilts are defined. Every other module imports
from here; nothing else hardcodes a ticker or a bound.

Design note (SPEC section 1): the universe is **fixed** and does not vary with
the investor's risk profile. An investor profile is a *mandate*, and a mandate
constrains an opportunity set - it does not change what the market contains.
Holding the universe fixed keeps the efficient frontier and the correlation
heatmap comparable across runs ("same opportunity set, different mandate").
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final, Literal, Mapping

import numpy as np
from numpy.typing import NDArray

RiskTolerance = Literal["low", "medium", "high"]
Objective = Literal["min_variance", "max_sharpe", "max_return_vol_capped"]
HorizonBucket = Literal["short", "medium_short", "medium", "long", "very_long"]
DataSource = Literal["live", "cache", "snapshot", "synthetic"]
Severity = Literal["info", "warning"]
RiskFreeRateSource = Literal["live", "default"]

FloatArray = NDArray[np.float64]


@dataclass(frozen=True, slots=True)
class Asset:
    """One instrument in the fixed universe.

    Attributes:
        ticker: Yahoo Finance symbol, also the public identifier in the API.
        name: Human-readable fund name rendered by the UI.
        asset_class: Coarse exposure label used for grouping in the UI.
        prior_weight: Weight in the market-proxy prior portfolio used by the
            reverse-optimization step (SPEC 2.2). Sums to 1.0 across assets.
    """

    ticker: str
    name: str
    asset_class: str
    prior_weight: float


#: Canonical ordering. `tickers[]`, `allocation[]`, `correlation_matrix.values`
#: and `risk_contribution[]` all follow this order, in every response.
ASSETS: Final[tuple[Asset, ...]] = (
    Asset("SPY", "SPDR S&P 500 ETF", "us_large_cap", 0.26),
    Asset("QQQ", "Invesco QQQ (Nasdaq-100)", "us_growth", 0.09),
    Asset("IWM", "iShares Russell 2000", "us_small_cap", 0.05),
    Asset("EFA", "iShares MSCI EAFE", "intl_developed", 0.10),
    Asset("EEM", "iShares MSCI Emerging Markets", "emerging_markets", 0.05),
    Asset("BND", "Vanguard Total Bond Market", "aggregate_bonds", 0.25),
    Asset("TLT", "iShares 20+ Year Treasury", "long_treasuries", 0.10),
    Asset("GLD", "SPDR Gold Shares", "commodities", 0.05),
    Asset("VNQ", "Vanguard Real Estate", "real_estate", 0.05),
)

TICKERS: Final[tuple[str, ...]] = tuple(asset.ticker for asset in ASSETS)
N_ASSETS: Final[int] = len(ASSETS)
ASSET_BY_TICKER: Final[Mapping[str, Asset]] = {a.ticker: a for a in ASSETS}
TICKER_INDEX: Final[Mapping[str, int]] = {t: i for i, t in enumerate(TICKERS)}

#: Market-proxy prior (~55% equity / 35% fixed income / 10% alternatives).
PRIOR_WEIGHTS: Final[FloatArray] = np.array(
    [asset.prior_weight for asset in ASSETS], dtype=np.float64
)
PRIOR_WEIGHTS.setflags(write=False)

EQUITY_TICKERS: Final[frozenset[str]] = frozenset({"SPY", "QQQ", "IWM", "EFA", "EEM"})
BONDS_TICKERS: Final[frozenset[str]] = frozenset({"BND", "TLT"})
ALTS_TICKERS: Final[frozenset[str]] = frozenset({"GLD", "VNQ"})


def _indices(sleeve: frozenset[str]) -> tuple[int, ...]:
    """Return canonical-order positions of the tickers in a sleeve."""
    return tuple(i for i, ticker in enumerate(TICKERS) if ticker in sleeve)


EQUITY_INDICES: Final[tuple[int, ...]] = _indices(EQUITY_TICKERS)
BONDS_INDICES: Final[tuple[int, ...]] = _indices(BONDS_TICKERS)
ALTS_INDICES: Final[tuple[int, ...]] = _indices(ALTS_TICKERS)

# --- Estimation constants (SPEC 2) ------------------------------------------

#: Trading days per year, used to annualise daily moments.
TRADING_DAYS_PER_YEAR: Final[int] = 252
#: Sharpe ratio the prior portfolio is assumed to earn, which calibrates the
#: risk-aversion scalar `delta` in the reverse-optimization step (SPEC 2.2).
SHARPE_TARGET: Final[float] = 0.40
#: Weight on the equilibrium (reverse-optimized) leg of the expected-return blend.
EQUILIBRIUM_BLEND_WEIGHT: Final[float] = 0.75
#: Winsorisation band applied to annualised historical means before blending.
HISTORICAL_MEAN_BOUNDS: Final[tuple[float, float]] = (-0.05, 0.15)
#: Final clamp on blended expected returns.
EXPECTED_RETURN_BOUNDS: Final[tuple[float, float]] = (0.0, 0.15)
#: Risk-free rate used when the `^IRX` fetch fails (SPEC 2.3).
DEFAULT_RISK_FREE_RATE: Final[float] = 0.0425
#: Yahoo symbol for the 13-week US Treasury bill yield, quoted in percent.
RISK_FREE_TICKER: Final[str] = "^IRX"

# --- Mandate constants (SPEC 3) ---------------------------------------------

#: GLD + VNQ sleeve cap, identical for every risk profile (SPEC 3.1).
ALTS_CAP: Final[float] = 0.15
#: Positions below this weight are de-minimis and removed by cleanup (SPEC 3.4).
MIN_WEIGHT: Final[float] = 0.005
#: Multiplicative/absolute slack applied by fallback ladder rung 2 (SPEC 3.3).
CONSTRAINT_RELAXATION: Final[float] = 0.05


@dataclass(frozen=True, slots=True)
class RiskProfile:
    """Baseline mandate for one risk tolerance, before the horizon tilt.

    Attributes:
        objective: Which program the optimizer solves (SPEC section 3).
        equity_floor: Minimum combined weight of the EQUITY sleeve.
        equity_cap: Maximum combined weight of the EQUITY sleeve.
        per_asset_max: Maximum weight of any single ticker. Not horizon-tilted;
            it exists to stop near-collinear pairs (SPY/QQQ correlate ~0.93)
            from collapsing into a single concentrated bet.
        vol_cap: Annualised volatility budget, or None when the objective does
            not need one.
    """

    objective: Objective
    equity_floor: float
    equity_cap: float
    per_asset_max: float
    vol_cap: float | None


#: Baseline bounds for the 8-15 year horizon bucket (SPEC 3.1), plus the
#: objective and volatility budget from the SPEC section 3 table.
RISK_PROFILES: Final[Mapping[RiskTolerance, RiskProfile]] = {
    "low": RiskProfile(
        objective="min_variance",
        equity_floor=0.15,
        equity_cap=0.40,
        per_asset_max=0.35,
        vol_cap=0.08,
    ),
    "medium": RiskProfile(
        objective="max_sharpe",
        equity_floor=0.35,
        equity_cap=0.70,
        per_asset_max=0.40,
        vol_cap=None,
    ),
    "high": RiskProfile(
        objective="max_return_vol_capped",
        equity_floor=0.60,
        equity_cap=0.95,
        per_asset_max=0.50,
        vol_cap=0.18,
    ),
}


@dataclass(frozen=True, slots=True)
class HorizonTilt:
    """Horizon-dependent adjustment to the equity band and volatility budget.

    Attributes:
        bucket: Public label echoed in `strategy.horizon_bucket`.
        min_years: Inclusive lower bound of the bucket.
        max_years: Inclusive upper bound of the bucket.
        cap_delta: Added to the baseline equity cap.
        floor_delta: Added to the baseline equity floor.
        vol_multiplier: Scales the baseline volatility budget.
    """

    bucket: HorizonBucket
    min_years: int
    max_years: int
    cap_delta: float
    floor_delta: float
    vol_multiplier: float


#: SPEC 3.2. Strictly, under Samuelson's result (i.i.d. returns, CRRA utility)
#: the optimal allocation is horizon-independent. We tilt anyway because of
#: documented mean reversion in equities (Campbell & Viceira), sequence-of-
#: returns risk at short horizons, and because it is how every target-date
#: fund is actually built.
HORIZON_TILTS: Final[tuple[HorizonTilt, ...]] = (
    HorizonTilt("short", 1, 3, -0.20, -0.15, 0.75),
    HorizonTilt("medium_short", 4, 7, -0.10, -0.05, 0.90),
    HorizonTilt("medium", 8, 15, 0.00, 0.00, 1.00),
    HorizonTilt("long", 16, 25, +0.10, +0.05, 1.10),
    HorizonTilt("very_long", 26, 50, +0.15, +0.10, 1.20),
)

MIN_TIME_HORIZON: Final[int] = HORIZON_TILTS[0].min_years
MAX_TIME_HORIZON: Final[int] = HORIZON_TILTS[-1].max_years


def horizon_tilt(time_horizon: int) -> HorizonTilt:
    """Return the tilt bucket containing `time_horizon`.

    Args:
        time_horizon: Investment horizon in whole years, within
            [MIN_TIME_HORIZON, MAX_TIME_HORIZON].

    Returns:
        The matching HorizonTilt.

    Raises:
        ValueError: If `time_horizon` falls outside every bucket. Request
            validation makes this unreachable from the API surface.
    """
    for tilt in HORIZON_TILTS:
        if tilt.min_years <= time_horizon <= tilt.max_years:
            return tilt
    raise ValueError(f"time_horizon {time_horizon} is outside every horizon bucket")


#: Fallback ladder rung 3 (SPEC 3.3): static strategic weights per profile.
#: Each row satisfies the profile's baseline equity band, per-ticker cap and
#: ALTS cap, so the rung can never return a portfolio that violates the
#: mandate it is standing in for.
STATIC_FALLBACK_WEIGHTS: Final[Mapping[RiskTolerance, FloatArray]] = {
    "low": np.array([0.15, 0.00, 0.00, 0.05, 0.00, 0.35, 0.35, 0.10, 0.00]),
    "medium": np.array([0.25, 0.07, 0.03, 0.08, 0.02, 0.30, 0.15, 0.07, 0.03]),
    "high": np.array([0.35, 0.15, 0.05, 0.12, 0.05, 0.13, 0.05, 0.06, 0.04]),
}

#: Backtest benchmark (SPEC 6): a static 60% SPY / 40% BND blend.
BENCHMARK_TICKER: Final[str] = "60/40"
BENCHMARK_LABEL: Final[str] = "60% SPY / 40% BND"
BENCHMARK_WEIGHTS: Final[Mapping[str, float]] = {"SPY": 0.60, "BND": 0.40}

#: Analytics sizing (SPEC 6).
FRONTIER_POINTS: Final[int] = 40
#: Percentile levels reported by the Monte Carlo fan chart.
MONTE_CARLO_PERCENTILES: Final[tuple[int, ...]] = (10, 25, 50, 75, 90)
