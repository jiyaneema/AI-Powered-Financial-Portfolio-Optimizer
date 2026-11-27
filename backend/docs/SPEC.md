# Portfolio Optimizer — Implementation Spec (v1.0)

This document is the single source of truth. Backend and frontend must both compute
and display numbers exactly as defined here.

## 0. Governing honesty rule

> An HTTP 200 means: the values in `allocation` and `metrics` are internally
> consistent and were produced by the optimizer from the stated `data_source`.
> It means nothing else.

Silently faking a number is the worst possible failure of this project — worse than a
visible error. Every degradation is therefore reported in `data_source`, `warnings[]`
and `disclaimer`, all of which are contractual and must be rendered by the UI.

---

## 1. Asset universe (FIXED — never varies by risk profile)

The investor profile is a *mandate*. A mandate constrains an opportunity set; it does
not change what the market contains. Keeping the universe fixed makes the efficient
frontier and correlation heatmap comparable across runs ("same opportunity set,
different mandate"). A varying universe makes the frontier jump and looks like a bug.

Canonical ordering (`tickers[]` — `allocation`, `correlation_matrix.values` and
`risk_contribution` MUST all follow it):

| # | Ticker | Name | Asset class | Prior weight |
|---|--------|------|-------------|--------------|
| 0 | SPY | SPDR S&P 500 ETF | us_large_cap | 0.26 |
| 1 | QQQ | Invesco QQQ (Nasdaq-100) | us_growth | 0.09 |
| 2 | IWM | iShares Russell 2000 | us_small_cap | 0.05 |
| 3 | EFA | iShares MSCI EAFE | intl_developed | 0.10 |
| 4 | EEM | iShares MSCI Emerging Markets | emerging_markets | 0.05 |
| 5 | BND | Vanguard Total Bond Market | aggregate_bonds | 0.25 |
| 6 | TLT | iShares 20+ Year Treasury | long_treasuries | 0.10 |
| 7 | GLD | SPDR Gold Shares | commodities | 0.05 |
| 8 | VNQ | Vanguard Real Estate | real_estate | 0.05 |

Prior weights sum to 1.00 and approximate the global market portfolio
(~55% equity, ~35% fixed income, ~10% alternatives).

Sleeves: `EQUITY = {SPY, QQQ, IWM, EFA, EEM}`, `BONDS = {BND, TLT}`,
`ALTS = {GLD, VNQ}`.

Why this set: `TLT` gives the low/negative stock–bond cell that makes minimum-variance
non-trivial. `SPY`/`QQQ` correlate ~0.93 — near-collinear on purpose, as the concrete
motivation for shrinkage and per-ticker caps. `GLD` diversifies against both.

**Lookback: 5 years of daily data** (~1,260 observations vs N=9, so T >> N). The window
includes the COVID crash and the 2022 rate shock, so drawdowns are real.

---

## 2. Estimation

### 2.1 Covariance — Ledoit–Wolf shrinkage (hand-implemented, constant-correlation target)

```
S          = sample covariance of daily returns
F          = constant-correlation target: F_ij = r_bar * sqrt(S_ii * S_jj), F_ii = S_ii
            where r_bar = mean off-diagonal sample correlation
shrinkage  = clamp(pi_hat / gamma_hat / T, 0, 1)      # Ledoit-Wolf (2004)
Sigma_d    = shrinkage * F + (1 - shrinkage) * S
Sigma      = Sigma_d * 252                            # annualised
```

`pi_hat` = sum of asymptotic variances of the sample covariance entries;
`gamma_hat` = squared Frobenius distance `||S - F||^2_F`. No `scikit-learn`.

### 2.2 Expected returns — reverse optimization (Black–Litterman with no views)

```
sigma_prior = sqrt(w_prior' Sigma w_prior)
delta       = SR_target / sigma_prior      # SR_target = 0.40
pi          = delta * Sigma @ w_prior      # implied equilibrium excess returns
mu_equi     = r_f + pi
```

This provably cannot produce corner solutions: optimizing with `mu = pi` and no
constraints recovers `w_prior` exactly. **That is a required unit test.**

Then blend a whisper of history:

```
mu_hist  = (annualised historical mean) winsorized to [-0.05, +0.15]
mu_final = clamp(0.75 * mu_equi + 0.25 * mu_hist, 0.0, 0.15)
```

**Why not plain historical means?** The standard error of a sample mean is `sigma/sqrt(T)`.
With `sigma = 16%` and 5 years of data that is ~7%/yr — signal-to-noise below 1. And
mean-variance optimization is maximally sensitive to exactly that input (Chopra &
Ziemba: errors in means cost ~10x errors in variances; Michaud: the "error maximizer").
Measured on 2021–2024 real data, naive historical means give BND −3.2%/yr, which drives
bond weight to exactly zero. Reverse optimization fixes this structurally.

### 2.3 Risk-free rate

Fetch `^IRX` (13-week T-bill, quoted in percent → divide by 100). On failure use
`0.0425` and report `metrics.risk_free_rate_source = "default"`.

---

## 3. Objective by risk tolerance

| Profile | Objective | Reasoning |
|---------|-----------|-----------|
| `low` | minimise variance (GMV) | Most robust point on the frontier — depends only on the covariance matrix, never on expected returns, the noisiest input. |
| `medium` | maximise Sharpe (tangency) | Tobin's separation theorem: the optimal risky portfolio for any investor with access to a risk-free asset. |
| `high` | maximise return s.t. `sigma_p <= vol_cap` | Unconstrained max-return degenerates to 100% of the highest-mu asset. A volatility budget is how real mandates are written. |

Base volatility caps: `low = 0.08`, `medium = None`, `high = 0.18`.
(Calibration: realized 60/40 vol ≈ 10–11%, S&P 500 long-run ≈ 15–16%.)

### 3.1 Constraints — baseline (horizon bucket 8–15 years)

| Profile | Equity floor | Equity cap | Per-ticker max |
|---------|--------------|------------|----------------|
| low | 0.15 | 0.40 | 0.35 |
| medium | 0.35 | 0.70 | 0.40 |
| high | 0.60 | 0.95 | 0.50 |

`ALTS` sleeve (GLD + VNQ) capped at **0.15** for every profile.
Long-only, fully invested: `w_i >= 0`, `sum(w) == 1`.

### 3.2 Horizon tilt (applied to floor AND cap, then clamped to [0,1] with floor <= cap)

| Horizon (years) | Bucket | Cap Δ | Floor Δ | Vol cap × |
|-----------------|--------|-------|---------|-----------|
| 1–3 | `short` | −0.20 | −0.15 | 0.75 |
| 4–7 | `medium_short` | −0.10 | −0.05 | 0.90 |
| 8–15 | `medium` | 0.00 | 0.00 | 1.00 |
| 16–25 | `long` | +0.10 | +0.05 | 1.10 |
| 26–50 | `very_long` | +0.15 | +0.10 | 1.20 |

**Defence if challenged:** strictly, under Samuelson's result (i.i.d. returns, CRRA
utility) the optimal allocation is horizon-independent. We tilt anyway because of
documented mean reversion in equities (Campbell & Viceira, *Strategic Asset
Allocation*), sequence-of-returns risk at short horizons, and because it matches how
every target-date fund is built (Vanguard glides ~90% equity at 40 years out to ~30%
at retirement).

### 3.3 Solver and fallback ladder

`scipy.optimize.minimize(method="SLSQP")`. Never return unconverged weights. Ladder:

1. Re-solve from 3 different starting points: equal-weight, `w_prior`, random Dirichlet.
2. Relax the binding constraint by 5% and retry.
3. Fall back to the profile's static strategic weights.

Each rung that is used emits a `warnings[]` entry naming it. Only total failure of all
three rungs is a 500 `OPTIMIZER_FAILED`.

### 3.4 Weight cleanup — ORDER OF OPERATIONS IS CRITICAL

```
1. solve -> raw weights
2. zero out any weight < 0.005 (0.5%)
3. renormalise so sum == 1
4. RECOMPUTE ALL METRICS from the cleaned weights   <-- never skip
5. round for display (section 4)
```

Skipping step 4 means the displayed Sharpe ratio belongs to a portfolio that is not the
one displayed. That is exactly the dishonesty this rebuild exists to remove.

---

## 4. Rounding — largest remainder method

Amounts, in integer cents:

```
total   = round(amount * 100)
raw_i   = weight_i * total
floor_i = floor(raw_i);  rem_i = raw_i - floor_i
deficit = total - sum(floor_i)
sort indices by (rem_i desc, weight_i desc, ticker asc)   # deterministic tiebreak
add 1 cent to the first `deficit` indices
amount_i = cents_i / 100
```

Percentages: identical algorithm on a 1000-unit basis (0.1% granularity) producing
`weight_pct` with one decimal.

Guarantees (both are required tests):
- `sum(allocation[].amount) == inputs.amount` exactly
- `sum(allocation[].weight_pct) == 100.0` exactly

The server is the single source of truth for displayed values. The frontend renders
`weight_pct` and `amount` verbatim and never re-rounds `weight`.

---

## 5. Metric definitions

| Field | Definition |
|-------|------------|
| `expected_annual_return` | `w' mu_final` |
| `annual_volatility` | `sqrt(w' Sigma w)` |
| `sharpe_ratio` | `(expected_annual_return - r_f) / annual_volatility` |
| `diversification_score` | `1 - sigma_p / sum(w_i * sigma_i)` — Choueifaty diversification ratio, rescaled to [0,1). Read as "fraction of weighted-average volatility eliminated by diversification". |
| `effective_holdings` | `1 / sum(w_i^2)` — "equivalent to N equal-weight positions" |
| `risk_contribution[i]` | `w_i * (Sigma w)_i / sigma_p^2` — component contribution to **variance**. Sums to exactly 1.0 (required test). |
| `backtest.historical_max_drawdown` | Max peak-to-trough decline of the realized backtest series. Lives inside `backtest`, not `metrics`, because it describes a realized series, not a forward-looking estimate. |

---

## 6. Analytics payloads

- **Efficient frontier**: exactly **40 points**, by sweeping a target-return constraint
  between the GMV return and the max achievable return under the *same* bounds the user's
  profile received. Include `optimal_point` = the solved portfolio.
- **Monte Carlo**: **annual** points, `horizon_years + 1` entries including `t = 0`
  anchored at `inputs.amount`. Percentiles `p10, p25, p50, p75, p90`, plus
  `terminal_values{p10, p50, p90}` and `probability_of_loss`.
  **Seed `np.random.default_rng` from a hash of the inputs** so identical inputs always
  produce identical charts. Default 10,000 simulations.
- **Backtest**: **monthly** points over the 5-year window (~61 points). Benchmark is a
  static **60/40 blend** (60% SPY / 40% BND), reported as
  `backtest.benchmark = {ticker: "60/40", label: "60% SPY / 40% BND"}`.
- **Correlation matrix**: 9×9, from the shrunk covariance, in canonical ticker order.

---

## 7. API

### `POST /api/v1/optimize`

Request:
```json
{ "amount": 10000, "time_horizon": 10, "risk_tolerance": "medium", "goal": "Retirement" }
```
Validation: `amount` in `(0, 1e9]`; `time_horizon` int in `[1, 50]`;
`risk_tolerance` in `{low, medium, high}`; `goal` string length 3–500.

Response (top-level keys):
`schema_version` `"1.0"` · `request_id` (uuid) · `generated_at` (ISO 8601) ·
`currency` `"USD"` · `inputs` (echo) · `data_source`
(`live|cache|snapshot|synthetic`) · `data_window {start, end, trading_days,
lookback_years}` · `disclaimer` (string, non-null whenever `data_source != "live"`) ·
`warnings[] {code, severity: info|warning, message}` · `tickers[]` (canonical order) ·
`universe[] {ticker, name, asset_class}` ·
`allocation[] {ticker, name, asset_class, weight, weight_pct, amount}` ·
`strategy {objective, equity_floor, equity_cap, per_asset_max, alts_cap, vol_cap,
horizon_bucket}` ·
`metrics {expected_annual_return, annual_volatility, sharpe_ratio, risk_free_rate,
risk_free_rate_source, diversification_score, effective_holdings}` ·
`efficient_frontier[] {volatility, expected_return, sharpe_ratio}` · `optimal_point` ·
`monte_carlo {horizon_years, simulations, points[], percentiles{...},
terminal_values{...}, probability_of_loss}` ·
`backtest {benchmark{ticker,label}, series[{date, portfolio, benchmark}], total_return,
benchmark_total_return, historical_max_drawdown}` ·
`correlation_matrix {tickers[], values[][]}` ·
`risk_contribution[] {ticker, contribution}` ·
`explanation {available, text, model, reason}`

### `POST /api/v1/explain`

Takes `{inputs, allocation, metrics}` so the UI can retry a failed or timed-out
explanation without re-running the optimizer. Stateless.

### `GET /api/v1/health`

`{status, market_data: "live"|"snapshot_only", llm_configured, cache_entries,
snapshot_as_of}` — this is what you show an interviewer to prove the degradation
tiers are deliberate.

---

## 8. Failure taxonomy

| Condition | Status | Behaviour |
|-----------|--------|-----------|
| Schema/validation failure | 422 | FastAPI/Pydantic default |
| Malformed JSON | 400 | error envelope |
| Live fetch fails, cache hit | 200 | `data_source: "cache"`, `info` warning |
| Live + cache fail, snapshot hit | 200 | `data_source: "snapshot"`, `warning` + disclaimer with as-of date. **Still real data.** |
| All real data unavailable | 200 | `data_source: "synthetic"`, `warning` + prominent disclaimer |
| Optimizer non-convergence | 200 after fallback ladder | warning names the rung used |
| Constraint set infeasible | 500 `CONSTRAINTS_INFEASIBLE` | unreachable — startup self-test guarantees it |
| LLM key missing | 200 | `explanation.available: false`, `reason: "not_configured"` |
| LLM timeout (> 8s) | 200 | `reason: "timeout"` |
| LLM error / quota / safety block | 200 | `reason: "upstream_error" / "quota_exceeded" / "blocked"` |
| Unhandled exception | 500 | generic message + `request_id`; **never** `str(exc)` in the body |

Error envelope:
```json
{ "error": { "code": "SNAKE_CASE", "message": "...", "details": null, "request_id": "uuid" } }
```

---

## 9. Hardening requirements

1. **Data tiering**: `live -> cache -> snapshot -> synthetic`. yfinance total timeout
   **4 seconds** — never hang 30s behind a captive portal. `backend/data/prices_snapshot.parquet`
   is committed so that with zero internet the demo still uses **real historical prices**.
2. **NaN/Inf sanitizer**: numpy `NaN` serialises to the bare literal `NaN`, which is invalid
   JSON and crashes `JSON.parse` in the browser (and looks like a frontend bug). A
   response-level sanitizer converts numpy scalars to Python floats and **raises** on any
   non-finite value instead of emitting it.
3. **Determinism**: Monte Carlo seeded from the inputs hash. Clicking twice must give the
   same chart.
4. **Explanation cache** keyed by `(inputs hash + rounded metrics hash)`, 8s hard timeout.
   Rehearsing warms the cache, so the demo is instant and the text is still genuinely generated.
5. **Startup self-test**: assert feasibility for all 3 × 50 `(risk_tolerance, time_horizon)`
   combinations and that `floor <= cap` after every horizon tilt.
6. **CORS**: explicit origin list, `allow_credentials=False` (no cookies are used).
   `allow_origins=["*"]` together with `allow_credentials=True` is invalid per the CORS
   spec and browsers reject it.
7. **The LLM never chooses allocations.** It receives the numbers the optimizer already
   produced and explains them. Nothing it returns can change a number.
