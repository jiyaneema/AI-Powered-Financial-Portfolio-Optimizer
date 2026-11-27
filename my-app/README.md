# Frontend — AI-Powered Financial Portfolio Optimizer

Next.js 15 (App Router) dashboard for the portfolio optimizer. Every number, chart and
label on screen comes from the FastAPI backend — there are no hardcoded figures in this
codebase.

See the [root README](../README.md) for the methodology and the backend.

---

## Quick start

```bash
npm install
cp .env.local.example .env.local   # defaults to http://localhost:8000
npm run dev
```

Open <http://localhost:3000>. The backend must be running on port 8000 or the dashboard
will show a "Cannot reach the optimizer API" state (by design — it never fabricates a
fallback portfolio).

| Script | Purpose |
| --- | --- |
| `npm run dev` | Dev server with hot reload |
| `npm run build` | Production build (also runs ESLint + type checking) |
| `npm run start` | Serve the production build |
| `npx tsc --noEmit` | Type check only |

## Configuration

| Variable | Default | Notes |
| --- | --- | --- |
| `NEXT_PUBLIC_API_URL` | `http://localhost:8000` | Backend base URL. `NEXT_PUBLIC_*` is inlined into the client bundle at **build** time, so Docker images take it as a build arg. |

## Routes

| Route | Type | What it is |
| --- | --- | --- |
| `/` | Static | Landing page — hero, method explainer, CTA |
| `/dashboard` | Static shell + client island | The optimizer: form on the left, results on the right |
| `/dashboard/loading.tsx` | — | Route-level loading UI |
| `/dashboard/error.tsx` | — | Route-level error boundary |
| `/not-found` | Static | 404 (returns a real 404 status) |

These are real routes. Browser back/forward and deep links work.

## Architecture

```
app/
  layout.tsx                  Geist fonts, metadata, ToastProvider
  page.tsx                    Landing
  error.tsx  not-found.tsx    Global boundaries
  globals.css                 Tailwind v4 @theme tokens (no tailwind.config.js)
  dashboard/
    page.tsx  loading.tsx  error.tsx
  components/
    DashboardClient.tsx       State machine: idle -> loading -> ready | error
    DashboardResults.tsx      Lays out banner, KPIs, strategy, 6 charts
    PortfolioForm.tsx         Validated input, disabled while in flight
    DataSourceBanner.tsx      Renders data_source / disclaimer / warnings[]
    KpiTiles.tsx              Return, volatility, Sharpe, diversification
    StrategyPanel.tsx         The constraints the optimizer actually applied
    ExplanationModal.tsx      Accessible dialog for the AI explanation
    charts/                   6 recharts components + shared theme
    form/  landing/  states/  ui/
lib/
  types.ts        Wire types, field-for-field with the backend contract
  api.ts          fetch client, ApiRequestError, 30s abort
  validation.ts   Client-side input rules mirroring the backend's
  format.ts       Intl number/currency/percent formatters
  palette.ts      Per-ticker colours + correlation diverging scale
  derive.ts       Monte Carlo band shaping for the fan chart
```

## Charts

All six are [recharts](https://recharts.org) and all six are driven by the API response.

| Component | Shows |
| --- | --- |
| `AllocationDonut` | Funded holdings by weight |
| `EfficientFrontierChart` | 40 frontier points + your portfolio marked |
| `MonteCarloFanChart` | p10–p90 projection bands over the horizon |
| `BacktestChart` | Growth of $1 vs a 60/40 benchmark |
| `CorrelationHeatmap` | 9×9 CSS-grid matrix, diverging scale |
| `RiskContributionBars` | Share of portfolio variance per holding |

Each chart has `role="img"`, an `aria-label`, and a screen-reader-only data table so the
numbers are available without sight. The heatmap's `aria-hidden` cells are paired with a
full table of values.

## Accessibility

- One `<h1>` per page with correct `h2`/`h3` nesting.
- Form fields use `aria-describedby` for hints and `aria-invalid` + `role="alert"` for errors.
- Risk tolerance is native radios with no pre-selected default — the form will not submit
  without an explicit choice, because silently defaulting to `medium` would mean showing a
  portfolio the user never asked for.
- `ExplanationModal` implements the full dialog contract: `role="dialog"`, `aria-modal`,
  Escape to close, focus trap, focus restored to the trigger, body scroll lock.
- `prefers-reduced-motion` disables all scroll-reveal and blob animation.

## Honesty in the UI

The backend reports which data tier produced the numbers (`live`, `cache`, `snapshot`,
`synthetic`) plus a `disclaimer` and a `warnings[]` array. The frontend is required to
surface all of it:

- `DataSourceBanner` renders a neutral note for `live`/`cache` and a prominent caution
  banner whenever a disclaimer is present.
- `StrategyPanel` prints the objective and all five constraint bounds that were applied,
  so the allocation is inspectable rather than magic.
- Percentages and dollar amounts are **not** rounded here. The server sends `weight_pct`
  and `amount` already rounded by largest-remainder so they sum exactly to 100.0 and to the
  amount entered. Rounding client-side would risk showing a different total than the server
  computed.
- Risk-contribution bars show only funded holdings and label the count honestly
  (`3 of 9`), rather than implying nine positions carry risk when only three are funded.

## Styling

Tailwind CSS v4, configured CSS-first in `globals.css` via `@theme` — there is no
`tailwind.config.js` and adding one would shadow the tokens. Fonts are Geist and Geist Mono
loaded through `next/font`.

## Stack

`next` 15.3.4 · `react` 19 · `typescript` 5 · `tailwindcss` 4 · `recharts` 3 ·
`framer-motion` 12 · `react-hot-toast` 2 · `react-icons` 5

No `any`, no `@ts-ignore`, no `@ts-expect-error` anywhere in `app/` or `lib/`.
