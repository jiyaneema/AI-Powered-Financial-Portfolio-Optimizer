# Portfolio Optimizer — Backend

A FastAPI service that solves a real mean-variance portfolio optimization
problem over a fixed nine-ETF universe, and reports honestly on every input it
could not get.

The governing rule, from [`docs/SPEC.md`](docs/SPEC.md), is worth stating first
because the whole design follows from it:

> An HTTP 200 means the values in `allocation` and `metrics` are internally
> consistent and were produced by the optimizer from the stated `data_source`.
> It means nothing else.

Nothing is hardcoded. No allocation is faked. Every degradation — stale prices,
a missing risk-free rate, an unavailable language model, a solver that needed a
restart — is named in `data_source`, `warnings[]` or `disclaimer`, all of which
are contractual and rendered by the UI.

---

## Quick start

```bash
cd backend
python3 -m venv .venv
./.venv/bin/pip install -r requirements-dev.txt

./.venv/bin/python -m pytest -q          # 165 tests, no network, no API key
./.venv/bin/uvicorn app.main:app --reload
```

```bash
curl -s localhost:8000/api/v1/health
curl -s -X POST localhost:8000/api/v1/optimize \
  -H 'Content-Type: application/json' \
  -d '{"amount":10000,"time_horizon":10,"risk_tolerance":"medium","goal":"Retirement"}'
```

Configuration is optional — see the repository-root `.env.example`. With **no
API key and no internet** the service still returns a complete numeric result;
only the written explanation is skipped, and it says so.

---

## The universe

Fixed, and deliberately so. An investor profile is a *mandate*; a mandate
constrains an opportunity set, it does not change what the market contains.
Keeping the universe fixed makes the frontier and the correlation heatmap
comparable across runs — "same opportunity set, different mandate".

| # | Ticker | Sleeve | Prior | Why it is here |
|---|--------|--------|-------|----------------|
| 0 | SPY | EQUITY | 0.26 | US large cap core |
| 1 | QQQ | EQUITY | 0.09 | Correlates ~0.93 with SPY — near-collinear *on purpose*, as the concrete motivation for shrinkage and per-ticker caps |
| 2 | IWM | EQUITY | 0.05 | US small cap |
| 3 | EFA | EQUITY | 0.10 | International developed |
| 4 | EEM | EQUITY | 0.05 | Emerging markets |
| 5 | BND | BONDS | 0.25 | Aggregate bonds |
| 6 | TLT | BONDS | 0.10 | Long treasuries — supplies the low/negative stock-bond cell that makes minimum-variance non-trivial |
| 7 | GLD | ALTS | 0.05 | Diversifies against both equities and duration |
| 8 | VNQ | ALTS | 0.05 | Real estate |

Lookback is five years of daily closes (~1,260 observations against N = 9, so
T >> N). The window spans the 2022 rate shock, so the drawdowns in the backtest
are real ones.

---

## The maths

### Covariance — Ledoit-Wolf shrinkage, hand-implemented

`app/services/estimators.py`. No `scikit-learn`.

```
S         = sample covariance of daily returns
F         = constant-correlation target: F_ij = r_bar * sqrt(S_ii * S_jj), F_ii = S_ii
shrinkage = clamp(pi_hat / gamma_hat / T, 0, 1)
Sigma     = (shrinkage * F + (1 - shrinkage) * S) * 252
```

Two bad estimators combine into a better one. `S` is unbiased but
high-variance and ill-conditioned; `F` has only N + 1 free parameters, so it is
biased but stable. The optimizer *inverts* this matrix, and inverting an
ill-conditioned one turns third-decimal-place noise in the SPY/QQQ covariance
into large, confident, meaningless spread positions. Shrinkage removes that
false precision — `tests/test_estimators.py` asserts the condition number
actually falls.

### Expected returns — reverse optimization

This is the part that matters most, because it is where a naive implementation
goes wrong invisibly.

The standard error of a sample mean is `sigma / sqrt(T)`. At `sigma = 16%` over
five years that is roughly 7%/yr: the signal-to-noise ratio is below one. And
mean-variance optimization is *maximally* sensitive to exactly that input —
Chopra & Ziemba measured errors in means as about ten times as costly as errors
in variances, which is why Michaud called the optimizer an "error maximizer".

Measured on real 2021-2024 data, the naive annualised historical means were SPY
+11.5%, GLD +2.6% and **BND −3.2%**. A plain historical-mean optimizer
therefore allocates **exactly 0%** to investment-grade bonds — an obviously
wrong portfolio produced by an obviously correct calculation.

The fix is structural. Invert the question: instead of asking what portfolio
some estimated returns imply, ask what returns the market's own portfolio
implies.

```
delta   = 0.40 / sqrt(w_prior' Sigma w_prior)   # risk aversion, calibrated to a 0.40 Sharpe
pi      = delta * Sigma @ w_prior               # implied equilibrium excess returns
mu_equi = r_f + pi
mu_hist = clip(annualised historical mean, -0.05, +0.15)
mu      = clip(0.75 * mu_equi + 0.25 * mu_hist, 0.0, 0.15)
```

This provably cannot produce a corner solution, because `Sigma^-1 pi =
delta * w_prior`. Optimizing with `mu = pi` and only the budget constraint
recovers the prior exactly — a required unit test, and one that starts from
equal weight rather than from the prior so a pass cannot be an artefact of the
starting point.

The risk-free rate comes from `^IRX` (13-week T-bill, quoted in percent), with
`metrics.risk_free_rate_source` reporting `live` or `default`.

### Objective by risk tolerance

| Profile | Objective | Why that one |
|---------|-----------|--------------|
| `low` | minimise variance | The most robust point on the frontier: it depends only on the covariance matrix and never on expected returns, the noisiest input |
| `medium` | maximise Sharpe | The tangency portfolio — under Tobin's separation theorem the optimal risky portfolio for any investor who also holds cash |
| `high` | maximise return s.t. `sigma_p <= vol_cap` | Unconstrained max-return is degenerate: it buys whichever asset has the largest *estimation error*. A volatility budget is how real mandates are written |

Bounds for the 8–15 year bucket, with `ALTS <= 0.15` and
`w_i >= 0, sum(w) == 1` always:

| Profile | Equity floor | Equity cap | Per-ticker max | Vol budget |
|---------|--------------|------------|----------------|------------|
| low | 0.15 | 0.40 | 0.35 | 0.08 |
| medium | 0.35 | 0.70 | 0.40 | — |
| high | 0.60 | 0.95 | 0.50 | 0.18 |

The horizon tilts both the floor and the cap, then clamps to `[0, 1]` and pulls
the floor down to the cap so the band can never invert. Strictly, under
Samuelson's result the optimal allocation is horizon-independent; we tilt
anyway because of documented mean reversion in equities (Campbell & Viceira),
sequence-of-returns risk at short horizons, and because it is how every
target-date fund is built.

One honest subtlety: for `high` the volatility number is a **hard constraint**
the solver enforces. For `low` it is a **reference target**, because the
objective already minimises volatility — adding the same quantity as a
constraint could only make a feasible problem infeasible. On real five-year
data the least volatile portfolio `low`'s bounds permit is around 9.1%, above
the 8% reference, and the response says so with an `info` warning
(`VOLATILITY_TARGET_UNREACHABLE`) rather than pretending otherwise.

### Solver and fallback ladder

`scipy.optimize.minimize(method="SLSQP")`. Unconverged weights are never
returned. Each rung that gets used names itself in `warnings[]`:

1. restart from equal-weight, `w_prior` and a seeded Dirichlet draw;
2. relax every soft bound by 5%;
3. fall back to the profile's static strategic weights.

A startup self-test proves all 3 × 50 `(risk_tolerance, time_horizon)` mandates
have a non-empty feasible set, analytically, before the service accepts
traffic. The service refuses to boot if any mandate fails — a
`CONSTRAINTS_INFEASIBLE` response must be unreachable, not merely unlikely.

### Weight cleanup — order matters

```
1. solve -> raw weights
2. zero any weight < 0.5%
3. restore full investment
4. RECOMPUTE ALL METRICS from the cleaned weights   <-- never skipped
5. round for display
```

Step 4 is the whole point. Skipping it means the displayed Sharpe ratio belongs
to a portfolio nobody holds, which is precisely the dishonesty this rebuild
exists to remove; `tests/test_optimizer.py` asserts the reported metrics equal
a fresh recomputation from the final weights.

Steps 2–3 have a trap: dropping a 0.3% position scales every survivor up, and a
holding sitting exactly on a 40% cap becomes 40.2%. So each cleanup pass pins
the dust at zero and **re-solves the same program**, keeping the result both
optimal and legal. If no pass can be both tidy and feasible, the raw weights
are returned untouched — cleanup is cosmetic, feasibility is not.

### Rounding — largest remainder

The same apportionment rule that turns vote shares into parliamentary seats,
with a `(remainder desc, weight desc, ticker asc)` tiebreak so the last cent is
deterministic. Guarantees, both tested:

- `sum(allocation[].amount) == inputs.amount` exactly, **in cents** — IEEE-754
  cannot represent most cent values, so the guarantee is stated and verified at
  the precision it actually holds at;
- `sum(allocation[].weight_pct) == 100.0` exactly.

The server is the single source of truth for displayed values. The frontend
renders `weight_pct` and `amount` verbatim and never re-rounds `weight`.

### Metrics

| Field | Definition |
|-------|------------|
| `expected_annual_return` | `w' mu` |
| `annual_volatility` | `sqrt(w' Sigma w)` |
| `sharpe_ratio` | `(expected_annual_return - r_f) / annual_volatility` |
| `diversification_score` | `1 - sigma_p / sum(w_i sigma_i)` — the fraction of weighted-average volatility that diversification removed |
| `effective_holdings` | `1 / sum(w_i^2)` — "equivalent to N equal-weight positions" |
| `risk_contribution[i]` | `w_i (Sigma w)_i / sigma_p^2` — contribution to **variance**, sums to exactly 1.0 |
| `backtest.historical_max_drawdown` | Worst peak-to-trough decline of the realised series, signed. It lives in `backtest`, not `metrics`, because it describes a realised series rather than a forward-looking estimate |

---

## Honest degradation

### Market data: `live -> cache -> snapshot -> synthetic`

The whole live phase shares a **4-second** wall-clock budget, so a captive
portal costs four seconds rather than thirty. Prices are fetched first with the
entire budget available to them, because without prices there is nothing to
optimize; the risk-free rate gets whatever is left.

| Tier | `data_source` | Real data? | Disclosure |
|------|---------------|-----------|------------|
| Live yfinance fetch | `live` | yes, current | none needed |
| On-disk cache (fresh within TTL, or a stale entry after a live failure) | `cache` | yes, possibly stale | `info` warning + disclaimer naming the age |
| `data/prices_snapshot.parquet`, committed | `snapshot` | **yes**, historical | `warning` + disclaimer with the as-of date |
| Seeded three-factor simulation | `synthetic` | **no** | `warning` + prominent disclaimer |

The committed snapshot is why a demo with zero internet still runs on real
historical prices. Rebuild it with:

```bash
./.venv/bin/python scripts/build_snapshot.py
```

The synthetic tier is not meant to be pretty — it is meant to preserve the
*shape* of the problem. It is a three-factor model (equity, rates, gold) whose
loadings are chosen so the implied volatilities and correlations land near
their realised values (SPY ~15.6%, BND ~5.6%, `corr(SPY, QQQ)` ~0.92,
`corr(SPY, TLT)` slightly negative), so the frontier and the heatmap still
behave like the real thing instead of degenerating into nine independent random
walks.

### The language model never chooses an allocation

`app/services/explainer.py` uses `google-genai` (the end-of-life
`google.generativeai` package is not used anywhere). It receives the portfolio
the optimizer already produced and is asked to explain it. The system
instruction forbids proposing a different allocation or introducing any number
it was not given, and nothing it returns can change a value in the response.

Failures are reported, not hidden: `explanation.available` goes false with a
machine-readable `reason` of `not_configured`, `timeout`, `upstream_error`,
`quota_exceeded` or `blocked`. There is an 8-second hard timeout and an
in-process cache keyed by the inputs plus the *rounded* metrics, so rehearsing
a demo warms the cache while the text stays genuinely generated.

### NaN sanitizer

A numpy `NaN` serialises to the bare literal `NaN`, which is invalid JSON and
crashes `JSON.parse` in the browser — where it looks like a frontend bug. A
response-level sanitizer walks every payload and **raises** rather than
emitting one.

### Determinism

Monte Carlo is seeded from a hash of the inputs, and the solver's Dirichlet
restart from a fixed seed. Clicking "optimize" twice gives an identical chart.

---

## API

| Endpoint | Purpose |
|----------|---------|
| `POST /api/v1/optimize` | The full result: allocation, metrics, frontier, Monte Carlo, backtest, correlations, explanation |
| `POST /api/v1/explain` | Stateless retry of a failed or timed-out explanation, given `{inputs, allocation, metrics}` — no re-optimization |
| `GET /api/v1/health` | `{status, market_data, llm_configured, cache_entries, snapshot_as_of}` — proof the degradation tiers are deliberate |

Validation: `amount` in `(0, 1e9]`, `time_horizon` an integer in `[1, 50]`,
`risk_tolerance` in `{low, medium, high}`, `goal` 3–500 characters. The full
response shape is SPEC section 7; a real example is committed at
[`fixtures/optimize.example.json`](fixtures/optimize.example.json) and a test
asserts it still validates against the Pydantic model.

Analytics sizing: the frontier is exactly 40 points swept between the
minimum-variance and maximum achievable return **under the same bounds the
user's profile received**; Monte Carlo is annual with `horizon_years + 1` points
anchored at `inputs.amount`; the backtest is monthly over the five-year window
against a static 60% SPY / 40% BND benchmark.

### Failures

| Condition | Status | Behaviour |
|-----------|--------|-----------|
| Schema violation | 422 | FastAPI/Pydantic default `{"detail": [...]}` |
| Malformed JSON | 400 | error envelope, `MALFORMED_JSON` |
| Any data-tier downgrade | 200 | `data_source` + `warnings[]` + `disclaimer` |
| Solver needed the ladder | 200 | warning naming the rung used |
| Any LLM failure | 200 | `explanation.available: false` + `reason` |
| Unhandled exception | 500 | generic message + `request_id`; **never** `str(exc)` in the body |

```json
{ "error": { "code": "SNAKE_CASE", "message": "...", "details": null, "request_id": "uuid" } }
```

Every request carries an `X-Request-ID` (supplied or generated), echoed in the
response body, the response header and every log line.

---

## Layout

```
app/
  universe.py            the 9 assets, sleeves, bound tables - the only place tickers live
  config.py              pydantic-settings; the only place the environment is read
  schemas.py             every Pydantic v2 request/response model (SPEC 7)
  errors.py              typed errors and their public codes
  main.py                app, routes, CORS, logging, handlers, NaN sanitizer, self-test
  services/
    price_sources.py     per-tier I/O: yfinance, parquet cache, snapshot
    market_data.py       the ladder policy and its disclosures
    synthetic.py         seeded three-factor price generator
    estimators.py        Ledoit-Wolf shrinkage, reverse optimization
    metrics.py           every metric formula, in one place, shared by optimizer and analytics
    problem.py           mandate resolution, the feasible set, the SLSQP driver
    optimizer.py         objectives, fallback ladder, weight cleanup
    rounding.py          largest-remainder apportionment
    analytics.py         frontier, Monte Carlo, backtest, correlations
    explainer.py         google-genai, cached and hard-timed-out
    pipeline.py          request assembly
scripts/
  build_snapshot.py      rebuild the committed offline price snapshot
  build_fixture.py       regenerate the committed example response
tests/                   165 tests; no network and no API key required
```
