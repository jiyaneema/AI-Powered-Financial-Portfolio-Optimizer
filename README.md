# AI-Powered Financial Portfolio Optimizer

A portfolio optimizer that builds a diversified multi-asset allocation from five years of
real market data, then uses an LLM to explain the result in plain English.

The optimization is genuine Markowitz mean-variance optimization solved with SLSQP. The
language model never chooses an allocation — it only describes numbers the optimizer
already produced.

---

## What it does

You enter an amount, a time horizon, a risk tolerance and a goal. The service:

1. Pulls five years of daily prices for a fixed nine-asset ETF universe.
2. Estimates a covariance matrix using Ledoit–Wolf shrinkage.
3. Derives expected returns by reverse optimization from a market-cap prior
   (Black–Litterman with no views).
4. Solves a constrained mean-variance problem whose objective and bounds are determined
   by your risk tolerance and horizon.
5. Returns the allocation plus an efficient frontier, a Monte Carlo projection, a
   historical backtest against a 60/40 benchmark, a correlation matrix and a risk
   decomposition.
6. Asks Gemini to explain *that* allocation. If no API key is configured, every number
   still works and the explanation panel honestly reports itself unavailable.

### Verified output — $10,000 over 10 years

| Risk | Objective | Allocation | Volatility | Expected return | Sharpe |
|---|---|---|---|---|---|
| `low` | minimize variance | BND 35.0% · TLT 22.9% · SPY 21.8% · GLD 15.0% · EFA 5.3% | 9.10% | 6.51% | 0.26 |
| `medium` | maximize Sharpe | SPY 40.0% · EFA 15.9% · BND 15.0% · GLD 15.0% · QQQ 14.1% | 13.69% | 9.62% | 0.40 |
| `high` | maximize return s.t. σ ≤ 18% | SPY 43.1% · QQQ 41.9% · GLD 15.0% | 18.00% | 11.28% | 0.40 |

Volatility rises monotonically with risk tolerance, and the `high` profile's 18%
volatility budget binds exactly. These are live numbers, not illustrations.

---

## Why the methodology is built this way

### Expected returns are not historical averages

The standard error of a sample mean is `σ/√T`. With `σ = 16%` and five years of data the
standard error on an annual mean return is roughly 7% — a signal-to-noise ratio below one.
Mean-variance optimization is maximally sensitive to exactly that input: Chopra and Ziemba
showed errors in means are about ten times more costly than errors in variances, which is
why Michaud called the optimizer an "error maximizer."

The problem is not hypothetical here. Over the lookback window used by this project, BND's
naive annualized historical mean is **−3.2%**. An optimizer fed that number allocates **zero**
to investment-grade bonds — which is obviously wrong advice, produced by a mathematically
correct optimizer fed a noisy input.

So expected returns come from reverse optimization instead:

```
π = δ · Σ · w_prior          implied equilibrium excess returns
δ = SR_target / σ_prior      risk aversion calibrated to a 0.40 target Sharpe
μ = r_f + π
```

This is internally consistent with the covariance matrix already estimated, and it
**provably cannot produce corner solutions** — optimizing with `μ = π` and no constraints
recovers `w_prior` exactly. There is a unit test that asserts this. A 25% weight of
winsorized historical return is then blended in so the estimate is not purely a prior.

### Covariance uses shrinkage

With nine assets and ~1,260 observations the sample covariance matrix is estimable, but
`SPY` and `QQQ` correlate at about 0.93. Near-collinear pairs make the inverse covariance
matrix unstable, so weights swing wildly on tiny data changes. Ledoit–Wolf shrinkage toward
a constant-correlation target fixes this. It is implemented directly in NumPy rather than
imported, which removed `scikit-learn` from the dependency tree entirely.

### Risk tolerance selects a different objective, not a different universe

| Profile | Objective | Reasoning |
|---|---|---|
| `low` | Global minimum variance | Depends only on the covariance matrix, never touching expected returns — the noisiest input. |
| `medium` | Maximum Sharpe (tangency) | Tobin's separation theorem: the optimal risky portfolio for any investor with access to a risk-free asset. |
| `high` | Maximum return subject to a volatility cap | Unconstrained maximum return degenerates to 100% of the single highest-μ asset. A volatility budget is how real mandates are actually written. |

The asset universe is fixed. A risk profile is a *mandate*, and a mandate constrains an
opportunity set rather than changing what the market contains. Keeping the universe fixed
also means the efficient frontier and correlation matrix stay comparable between runs.

### The asset universe

| Ticker | Exposure | Sleeve |
|---|---|---|
| `SPY` | US large cap | Equity |
| `QQQ` | US growth / tech | Equity |
| `IWM` | US small cap | Equity |
| `EFA` | International developed | Equity |
| `EEM` | Emerging markets | Equity |
| `BND` | US aggregate bonds | Fixed income |
| `TLT` | Long treasuries | Fixed income |
| `GLD` | Gold | Alternatives |
| `VNQ` | Real estate | Alternatives |

The five-year lookback deliberately contains both the COVID crash and the 2022 rate shock,
so drawdowns are real and the stock-bond correlation regime shift is visible in the data.

---

## Honesty by design

The original version of this project returned a hardcoded allocation and asked an LLM to
justify it. The rebuild treats fabricated numbers as the worst possible failure, so
honesty is part of the API contract rather than a convention.

**Every response states where its data came from**, via a four-tier ladder:

| `data_source` | Meaning |
|---|---|
| `live` | Fetched from Yahoo Finance just now. |
| `cache` | Recent live data reused from disk. |
| `snapshot` | The committed `prices_snapshot.parquet` — **still real historical prices**. |
| `synthetic` | Simulated. Carries a prominent disclaimer. |

Anything other than `live` sets a non-null `disclaimer`, which the UI is contractually
required to render as a banner. The committed snapshot (92 KB of real closes, 1,258
trading days × 9 tickers) means the app produces genuine results with no internet at all.

A `200` response means one specific thing, documented at the top of the spec: *the values
in `allocation` and `metrics` are internally consistent and were produced by the optimizer
from the stated `data_source`.* It means nothing else.

Supporting guarantees:

- **Displayed figures are computed server-side**, so the frontend cannot round differently
  from the backend. `weight_pct` sums to exactly `100.0` and `amount` sums to exactly the
  input, enforced by largest-remainder rounding on integer cents and asserted in tests.
- **Metrics are recomputed after weight cleanup.** Sub-0.5% dust positions are removed and
  the portfolio is re-solved, so the displayed Sharpe ratio always belongs to the portfolio
  actually displayed.
- **A `strategy` object reports the exact constraints applied**, so the reasoning is
  inspectable rather than asserted.
- **Monte Carlo is seeded from a hash of the inputs**, so identical inputs always produce
  identical charts.
- **Raw exceptions never reach the client.** Unhandled errors return a generic message plus
  a `request_id`; details go to the logs only.
- **The optimizer never returns unconverged weights.** It re-solves from three starting
  points, then relaxes the binding constraint, then falls back to static strategic weights —
  and names the rung it used in `warnings[]`.

One honest deviation worth noting: the `low` profile targets 8% volatility but achieves
9.10%. Its own mandate makes 8% unreachable — the 0.35 per-ticker cap and 0.15 equity floor
force a minimum. Rather than silently widening the bound, the response carries a
`VOLATILITY_TARGET_UNREACHABLE` warning at `info` severity.

---

## Architecture

```
backend/
  app/
    universe.py              9-ticker universe, prior weights, risk & horizon bound tables
    config.py                typed settings (pydantic-settings)
    schemas.py               Pydantic v2 request/response contract
    errors.py                error envelope + status taxonomy
    main.py                  FastAPI app, CORS, logging, startup self-test
    services/
      market_data.py         4-tier loader (live → cache → snapshot → synthetic)
      price_sources.py       per-tier I/O
      synthetic.py           seeded GBM fallback
      estimators.py          Ledoit-Wolf shrinkage + reverse optimization
      problem.py             constraint construction from profile + horizon
      optimizer.py           SLSQP solve + fallback ladder + weight cleanup
      metrics.py             shared formulas (single source of truth)
      analytics.py           frontier, Monte Carlo, backtest, correlation, risk contribution
      rounding.py            largest-remainder rounding
      explainer.py           Gemini client, 8s timeout, response cache
      pipeline.py            assembly
  data/prices_snapshot.parquet    committed real price history
  fixtures/optimize.example.json  a real captured response; the frontend builds against it
  docs/SPEC.md                    the authoritative contract and methodology document
  tests/                          165 tests

my-app/
  lib/            wire types, API client, formatters, ticker palette, validation
  app/            landing route, /dashboard route, loading/error/not-found boundaries
  app/components/ form, KPI tiles, strategy panel, data-source banner, modal
    charts/       allocation donut, efficient frontier, Monte Carlo fan,
                  backtest vs 60/40, correlation heatmap, risk contribution
```

### API

| Endpoint | Purpose |
|---|---|
| `POST /api/v1/optimize` | The full dashboard payload in one round trip. |
| `POST /api/v1/explain` | Stateless retry of just the LLM narrative. |
| `GET /api/v1/health` | Data tier, whether the LLM is configured, cache size, snapshot date. |

Status codes: `422` for schema violations, `400` for malformed JSON, `500` only for genuine
server faults (with no exception text in the body). Degraded data and an unavailable LLM are
reported inside a `200` with explicit `warnings[]` — because the numbers are still real and
the user can still learn from them.

### Stack

Backend: Python 3.14 · FastAPI · Pydantic v2 · NumPy · pandas · SciPy · yfinance · PyArrow ·
google-genai
Frontend: Next.js 15 (App Router) · React 19 · TypeScript · Tailwind v4 · Recharts ·
Framer Motion

No `scikit-learn`, no PyPortfolioOpt, no cvxpy. The optimizer is implemented directly
against `scipy.optimize.minimize`.

---

## Running it

### Docker (one command)

```bash
docker compose up --build
```

Frontend on `http://localhost:3000`, backend on `http://localhost:8000`.

### Locally

**Backend**

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp ../.env.example .env        # optional: add GOOGLE_API_KEY for AI explanations
uvicorn app.main:app --reload --port 8000
```

**Frontend**

```bash
cd my-app
npm install
cp .env.local.example .env.local
npm run dev
```

An API key is optional. Without one, every number still works — only the AI explanation
paragraph is skipped, and the UI says so.

### Tests

```bash
cd backend && pip install -r requirements-dev.txt && pytest       # 165 tests
cd my-app && npx tsc --noEmit && npm run build
```

The backend test suite runs without network access by design: the loader falls back to the
committed snapshot, so tests exercise real historical data rather than mocks.

Three tests are worth reading first:

- `test_estimators.py` — unconstrained optimization with `μ = π` recovers `w_prior`,
  proving reverse optimization cannot produce corner solutions.
- `test_rounding.py` — displayed percentages sum to exactly `100.0` and dollar amounts sum
  to exactly the input, for randomized weight vectors.
- `test_optimizer.py` — risk contributions sum to `1.0`, bounds are respected, and the three
  risk profiles produce strictly increasing volatility.

---

## Configuration

See `.env.example`. Every setting has a working default.

| Variable | Default | Purpose |
|---|---|---|
| `GOOGLE_API_KEY` | *(empty)* | Optional. Enables AI explanations. |
| `GEMINI_MODEL` | `gemini-2.5-flash` | Model used for explanations. |
| `LLM_TIMEOUT_SECONDS` | `20` | Hard timeout on the explanation call. |
| `CORS_ORIGINS` | `http://localhost:3000,...` | Explicit allowlist. |
| `MARKET_DATA_CACHE_TTL` | `3600` | Seconds before a cached fetch goes stale. |
| `MARKET_DATA_LOOKBACK_YEARS` | `5` | Estimation window. |
| `FORCE_SYNTHETIC_DATA` | `false` | Forces the bottom data tier, for testing. |
| `RISK_FREE_RATE` | `0.0425` | Fallback when the live `^IRX` fetch fails. |
| `MONTE_CARLO_SIMULATIONS` | `10000` | Simulated paths. |
| `LOG_LEVEL` | `INFO` | Logging verbosity. |

---

## Disclaimer

This is an engineering portfolio project built to demonstrate quantitative methods and API
design. It is not investment advice. Past performance does not predict future returns, and
the forward-looking figures are model outputs, not forecasts.
