"""Pydantic v2 request and response models - the wire contract of SPEC 7.

Field names here are contractual: the frontend is built against them. Response
models use `extra="forbid"` so a typo in the assembly layer fails loudly in
tests instead of silently shipping a field the UI will never read.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.universe import (
    DataSource,
    HorizonBucket,
    MAX_TIME_HORIZON,
    MIN_TIME_HORIZON,
    Objective,
    RiskFreeRateSource,
    RiskTolerance,
    Severity,
)

SCHEMA_VERSION = "1.0"
CURRENCY = "USD"
MAX_AMOUNT = 1e9

ExplanationReason = Literal[
    "not_configured", "timeout", "upstream_error", "quota_exceeded", "blocked"
]


class _Payload(BaseModel):
    """Base for every server-produced model: immutable and typo-proof."""

    model_config = ConfigDict(frozen=True, extra="forbid")


class OptimizeRequest(BaseModel):
    """Investor mandate submitted by the UI (SPEC 7)."""

    model_config = ConfigDict(extra="ignore")

    amount: float = Field(gt=0.0, le=MAX_AMOUNT)
    time_horizon: int = Field(ge=MIN_TIME_HORIZON, le=MAX_TIME_HORIZON)
    risk_tolerance: RiskTolerance
    goal: str = Field(min_length=3, max_length=500)


class DataWindow(_Payload):
    """Calendar span and sample size actually used by the estimators."""

    start: str
    end: str
    trading_days: int
    lookback_years: int


class ApiWarning(_Payload):
    """One honestly-reported degradation. The UI must render these."""

    code: str
    severity: Severity
    message: str


class UniverseAsset(_Payload):
    """Static description of one instrument, in canonical order."""

    ticker: str
    name: str
    asset_class: str


class AllocationItem(_Payload):
    """One line of the recommended portfolio.

    `weight` is the exact optimizer output; `weight_pct` and `amount` are the
    server-rounded display values (SPEC 4) and must be rendered verbatim.
    """

    ticker: str
    name: str
    asset_class: str
    weight: float
    weight_pct: float
    amount: float


class Strategy(_Payload):
    """The resolved mandate: objective plus every bound that was enforced."""

    objective: Objective
    equity_floor: float
    equity_cap: float
    per_asset_max: float
    alts_cap: float
    vol_cap: float | None
    horizon_bucket: HorizonBucket


class Metrics(_Payload):
    """Forward-looking portfolio statistics, recomputed after weight cleanup."""

    expected_annual_return: float
    annual_volatility: float
    sharpe_ratio: float
    risk_free_rate: float
    risk_free_rate_source: RiskFreeRateSource
    diversification_score: float
    effective_holdings: float


class FrontierPoint(_Payload):
    """One point on the efficient frontier, or the solved portfolio itself."""

    volatility: float
    expected_return: float
    sharpe_ratio: float


class MonteCarloPoint(_Payload):
    """Percentile band of simulated portfolio value at one annual step."""

    year: int
    p10: float
    p25: float
    p50: float
    p75: float
    p90: float


class MonteCarloPercentiles(_Payload):
    """Column-oriented view of `points`, one list per percentile."""

    p10: list[float]
    p25: list[float]
    p50: list[float]
    p75: list[float]
    p90: list[float]


class TerminalValues(_Payload):
    """Simulated portfolio value at the end of the horizon."""

    p10: float
    p50: float
    p90: float


class MonteCarlo(_Payload):
    """Seeded forward simulation (SPEC 6). Identical inputs give identical output."""

    horizon_years: int
    simulations: int
    points: list[MonteCarloPoint]
    percentiles: MonteCarloPercentiles
    terminal_values: TerminalValues
    probability_of_loss: float


class BacktestBenchmark(_Payload):
    """Identity of the comparison portfolio."""

    ticker: str
    label: str


class BacktestPoint(_Payload):
    """Month-end value of the portfolio and the benchmark, in `currency`."""

    date: str
    portfolio: float
    benchmark: float


class Backtest(_Payload):
    """Realized monthly history over the lookback window (SPEC 6).

    `historical_max_drawdown` lives here rather than in `metrics` because it
    describes a realized series, not a forward-looking estimate.
    """

    benchmark: BacktestBenchmark
    series: list[BacktestPoint]
    total_return: float
    benchmark_total_return: float
    historical_max_drawdown: float


class CorrelationMatrix(_Payload):
    """9x9 correlation matrix derived from the shrunk covariance."""

    tickers: list[str]
    values: list[list[float]]


class RiskContributionItem(_Payload):
    """Share of portfolio variance attributable to one holding. Sums to 1.0."""

    ticker: str
    contribution: float


class Explanation(_Payload):
    """Plain-English narration of numbers the optimizer already produced.

    The model never chooses or alters an allocation (SPEC 9.7). When
    `available` is false, `reason` says why and the UI renders the numbers
    without narration.
    """

    available: bool
    text: str | None = None
    model: str | None = None
    reason: ExplanationReason | None = None


class OptimizeResponse(_Payload):
    """Full optimizer response (SPEC 7).

    An HTTP 200 means `allocation` and `metrics` are internally consistent and
    were produced by the optimizer from the stated `data_source`. It means
    nothing else.
    """

    schema_version: Literal["1.0"] = SCHEMA_VERSION
    request_id: str
    generated_at: datetime
    currency: Literal["USD"] = CURRENCY
    inputs: OptimizeRequest
    data_source: DataSource
    data_window: DataWindow
    disclaimer: str | None
    warnings: list[ApiWarning]
    tickers: list[str]
    universe: list[UniverseAsset]
    allocation: list[AllocationItem]
    strategy: Strategy
    metrics: Metrics
    efficient_frontier: list[FrontierPoint]
    optimal_point: FrontierPoint
    monte_carlo: MonteCarlo
    backtest: Backtest
    correlation_matrix: CorrelationMatrix
    risk_contribution: list[RiskContributionItem]
    explanation: Explanation

    @model_validator(mode="after")
    def _disclaimer_required_off_live(self) -> OptimizeResponse:
        """Enforce the SPEC 7 rule that non-live data always carries a disclaimer.

        Returns:
            The validated response.

        Raises:
            ValueError: If `data_source` is not `live` and `disclaimer` is unset.
        """
        if self.data_source != "live" and not self.disclaimer:
            raise ValueError(f"data_source={self.data_source!r} requires a disclaimer")
        return self


class ExplainRequest(BaseModel):
    """Stateless explanation retry payload (SPEC 7)."""

    model_config = ConfigDict(extra="ignore")

    inputs: OptimizeRequest
    allocation: list[AllocationItem] = Field(min_length=1)
    metrics: Metrics


class ExplainResponse(_Payload):
    """Response of `POST /api/v1/explain`."""

    schema_version: Literal["1.0"] = SCHEMA_VERSION
    request_id: str
    generated_at: datetime
    explanation: Explanation


class HealthResponse(_Payload):
    """Operational view of the degradation tiers (SPEC 7)."""

    status: Literal["ok"]
    market_data: Literal["live", "snapshot_only"]
    llm_configured: bool
    cache_entries: int
    snapshot_as_of: str | None


class ErrorDetail(_Payload):
    """Body of the error envelope. Never contains `str(exc)`."""

    code: str
    message: str
    details: str | None = None
    request_id: str


class ErrorEnvelope(_Payload):
    """Error response wrapper (SPEC 8)."""

    error: ErrorDetail
