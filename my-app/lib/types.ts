/**
 * Wire types for the Portfolio Optimizer API.
 *
 * These mirror `backend/docs/SPEC.md` section 7 field-for-field. Nothing here is
 * invented: if a field is not in the spec it is not in this file. Values the UI
 * needs but the API does not send are derived client-side in `lib/derive.ts`.
 */

/** SPEC §7 — `data_source`. The honesty tier the numbers were produced from. */
export type DataSource = 'live' | 'cache' | 'snapshot' | 'synthetic';

/** SPEC §7 — request `risk_tolerance`. Drives the objective in SPEC §3. */
export type RiskTolerance = 'low' | 'medium' | 'high';

/** SPEC §7 — `warnings[].severity`. */
export type WarningSeverity = 'info' | 'warning';

/** SPEC §3.2 — horizon bucket names. */
export type HorizonBucket = 'short' | 'medium_short' | 'medium' | 'long' | 'very_long';

/** SPEC §7 — `POST /api/v1/optimize` request body. */
export interface OptimizeRequest {
  /** Dollars to invest. Server validates `(0, 1e9]`. */
  readonly amount: number;
  /** Whole years. Server validates `[1, 50]`. */
  readonly time_horizon: number;
  readonly risk_tolerance: RiskTolerance;
  /** Free text, 3–500 characters. */
  readonly goal: string;
}

/** SPEC §1 — one row of the fixed asset universe. */
export interface UniverseAsset {
  readonly ticker: string;
  readonly name: string;
  readonly asset_class: string;
}

/** SPEC §7 — `allocation[]`. `weight_pct` and `amount` are render-verbatim (SPEC §4). */
export interface Allocation {
  readonly ticker: string;
  readonly name: string;
  readonly asset_class: string;
  /** Raw solver weight in [0, 1]. Never re-rounded by the UI. */
  readonly weight: number;
  /** Server-rounded percentage, one decimal. Sums to exactly 100.0. */
  readonly weight_pct: number;
  /** Server-rounded dollars. Sums to exactly `inputs.amount`. */
  readonly amount: number;
}

/** SPEC §7 — `strategy`. The "show your reasoning" artifact. */
export interface Strategy {
  readonly objective: string;
  readonly equity_floor: number;
  readonly equity_cap: number;
  readonly per_asset_max: number;
  readonly alts_cap: number;
  /** `null` for the max-Sharpe profile, which has no volatility budget. */
  readonly vol_cap: number | null;
  readonly horizon_bucket: HorizonBucket;
}

/** SPEC §5 — forward-looking metrics, all recomputed from cleaned weights. */
export interface Metrics {
  readonly expected_annual_return: number;
  readonly annual_volatility: number;
  readonly sharpe_ratio: number;
  readonly risk_free_rate: number;
  /** SPEC §2.3 — `"default"` when the `^IRX` fetch failed. */
  readonly risk_free_rate_source: string;
  readonly diversification_score: number;
  readonly effective_holdings: number;
}

/** SPEC §7 — `data_window`. The estimation sample behind every number. */
export interface DataWindow {
  readonly start: string;
  readonly end: string;
  readonly trading_days: number;
  readonly lookback_years: number;
}

/** SPEC §7 — one entry of `warnings[]`. Contractual: must be rendered. */
export interface Warning {
  readonly code: string;
  readonly severity: WarningSeverity;
  readonly message: string;
}

/** SPEC §6 — one of the 40 frontier points, and the shape of `optimal_point`. */
export interface FrontierPoint {
  readonly volatility: number;
  readonly expected_return: number;
  readonly sharpe_ratio: number;
}

/** SPEC §6 — one annual Monte Carlo observation, `t = 0` anchored at `inputs.amount`. */
export interface MonteCarloPoint {
  readonly year: number;
  readonly p10: number;
  readonly p25: number;
  readonly p50: number;
  readonly p75: number;
  readonly p90: number;
}

/** SPEC §6 — percentile paths as parallel arrays, one entry per annual point. */
export interface MonteCarloPercentiles {
  readonly p10: number[];
  readonly p25: number[];
  readonly p50: number[];
  readonly p75: number[];
  readonly p90: number[];
}

/** SPEC §6 — terminal distribution of the simulated portfolio value. */
export interface MonteCarloTerminalValues {
  readonly p10: number;
  readonly p50: number;
  readonly p90: number;
}

/** SPEC §7 — `monte_carlo`. */
export interface MonteCarlo {
  readonly horizon_years: number;
  readonly simulations: number;
  readonly points: MonteCarloPoint[];
  readonly percentiles: MonteCarloPercentiles;
  readonly terminal_values: MonteCarloTerminalValues;
  /** Probability the terminal value lands below the amount invested, in [0, 1]. */
  readonly probability_of_loss: number;
}

/** SPEC §6 — the static 60/40 comparison sleeve. */
export interface BacktestBenchmark {
  readonly ticker: string;
  readonly label: string;
}

/** SPEC §6 — one monthly point of the realized backtest. */
export interface BacktestPoint {
  readonly date: string;
  readonly portfolio: number;
  readonly benchmark: number;
}

/** SPEC §7 — `backtest`. Realized, not forward-looking. */
export interface Backtest {
  readonly benchmark: BacktestBenchmark;
  readonly series: BacktestPoint[];
  readonly total_return: number;
  readonly benchmark_total_return: number;
  /** SPEC §5 — max peak-to-trough decline of the realized series. */
  readonly historical_max_drawdown: number;
}

/** SPEC §6 — 9×9 correlation matrix in canonical ticker order. */
export interface CorrelationMatrix {
  readonly tickers: string[];
  readonly values: number[][];
}

/** SPEC §5 — component contribution to portfolio variance. Sums to 1.0. */
export interface RiskContribution {
  readonly ticker: string;
  readonly contribution: number;
}

/** SPEC §7/§8 — the LLM narrative, which never influences a number. */
export interface Explanation {
  readonly available: boolean;
  readonly text: string | null;
  readonly model: string | null;
  /** `not_configured | timeout | upstream_error | quota_exceeded | blocked`. */
  readonly reason: string | null;
}

/** SPEC §7 — `POST /api/v1/optimize` 200 response. */
export interface OptimizeResponse {
  readonly schema_version: string;
  readonly request_id: string;
  readonly generated_at: string;
  readonly currency: string;
  readonly inputs: OptimizeRequest;
  readonly data_source: DataSource;
  readonly data_window: DataWindow;
  /** Non-null whenever `data_source !== 'live'`. */
  readonly disclaimer: string | null;
  readonly warnings: Warning[];
  readonly tickers: string[];
  readonly universe: UniverseAsset[];
  readonly allocation: Allocation[];
  readonly strategy: Strategy;
  readonly metrics: Metrics;
  readonly efficient_frontier: FrontierPoint[];
  readonly optimal_point: FrontierPoint;
  readonly monte_carlo: MonteCarlo;
  readonly backtest: Backtest;
  readonly correlation_matrix: CorrelationMatrix;
  readonly risk_contribution: RiskContribution[];
  readonly explanation: Explanation;
}

/** SPEC §7 — `POST /api/v1/explain` request body. Stateless retry payload. */
export interface ExplainRequest {
  readonly inputs: OptimizeRequest;
  readonly allocation: Allocation[];
  readonly metrics: Metrics;
}

/** SPEC §8 — the body of the error envelope. */
export interface ApiError {
  readonly code: string;
  readonly message: string;
  readonly details: unknown;
  readonly request_id: string;
}

/** SPEC §8 — `{ "error": { ... } }`. */
export interface ApiErrorEnvelope {
  readonly error: ApiError;
}
