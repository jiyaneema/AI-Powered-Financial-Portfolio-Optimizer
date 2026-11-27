/**
 * The only place numbers become strings.
 *
 * Components must never call `toFixed` or build their own `Intl.NumberFormat`:
 * a single formatter set is what keeps "8.2%" from sitting next to "8.20 %".
 */

const CURRENCY_WHOLE = new Intl.NumberFormat('en-US', {
  style: 'currency',
  currency: 'USD',
  maximumFractionDigits: 0,
});

const CURRENCY_CENTS = new Intl.NumberFormat('en-US', {
  style: 'currency',
  currency: 'USD',
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});

const CURRENCY_COMPACT = new Intl.NumberFormat('en-US', {
  style: 'currency',
  currency: 'USD',
  notation: 'compact',
  maximumFractionDigits: 1,
});

const MONTH_YEAR = new Intl.DateTimeFormat('en-US', {
  month: 'short',
  year: 'numeric',
  timeZone: 'UTC',
});

const LONG_DATE = new Intl.DateTimeFormat('en-US', {
  month: 'short',
  day: 'numeric',
  year: 'numeric',
  timeZone: 'UTC',
});

const DATE_TIME = new Intl.DateTimeFormat('en-US', {
  month: 'short',
  day: 'numeric',
  year: 'numeric',
  hour: 'numeric',
  minute: '2-digit',
});

function percentFormatter(digits: number): Intl.NumberFormat {
  return new Intl.NumberFormat('en-US', {
    style: 'percent',
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
}

const PERCENT_0 = percentFormatter(0);
const PERCENT_1 = percentFormatter(1);
const PERCENT_2 = percentFormatter(2);

function percentByDigits(digits: number): Intl.NumberFormat {
  if (digits === 0) return PERCENT_0;
  if (digits === 2) return PERCENT_2;
  return PERCENT_1;
}

/** `0.0824` → `"8.2%"`. Use for every API field that is a fraction of 1. */
export function formatPercent(fraction: number, digits = 1): string {
  if (!Number.isFinite(fraction)) return '—';
  return percentByDigits(digits).format(fraction);
}

/** `0.0824` → `"+8.2%"`. Zero renders unsigned. */
export function formatSignedPercent(fraction: number, digits = 1): string {
  if (!Number.isFinite(fraction)) return '—';
  const body = percentByDigits(digits).format(Math.abs(fraction));
  if (fraction > 0) return `+${body}`;
  if (fraction < 0) return `−${body}`;
  return body;
}

/**
 * `12.3` → `"12.3%"` for values the server already expressed in percentage
 * points (`allocation[].weight_pct`, `risk_contribution` after scaling).
 */
export function formatPercentPoints(points: number, digits = 1): string {
  if (!Number.isFinite(points)) return '—';
  return `${points.toFixed(digits)}%`;
}

/** `10000` → `"$10,000"`. */
export function formatCurrency(usd: number): string {
  if (!Number.isFinite(usd)) return '—';
  return CURRENCY_WHOLE.format(usd);
}

/** `3812.57` → `"$3,812.57"`. Allocation amounts are cent-exact, so show cents. */
export function formatCurrencyCents(usd: number): string {
  if (!Number.isFinite(usd)) return '—';
  return CURRENCY_CENTS.format(usd);
}

/** `1250000` → `"$1.3M"`. For axis ticks and dense tiles. */
export function formatCompactCurrency(usd: number): string {
  if (!Number.isFinite(usd)) return '—';
  return CURRENCY_COMPACT.format(usd);
}

/** `0.6412` → `"0.64"`. For unitless ratios such as the Sharpe ratio. */
export function formatRatio(value: number, digits = 2): string {
  if (!Number.isFinite(value)) return '—';
  return value.toFixed(digits);
}

/** `2021-03-31` → `"Mar 2021"`. */
export function formatMonthYear(iso: string): string {
  const parsed = new Date(iso);
  if (Number.isNaN(parsed.getTime())) return iso;
  return MONTH_YEAR.format(parsed);
}

/** `2021-03-31` → `"Mar 31, 2021"`. */
export function formatLongDate(iso: string): string {
  const parsed = new Date(iso);
  if (Number.isNaN(parsed.getTime())) return iso;
  return LONG_DATE.format(parsed);
}

/** ISO 8601 timestamp → `"Mar 31, 2021, 4:05 PM"`. */
export function formatTimestamp(iso: string): string {
  const parsed = new Date(iso);
  if (Number.isNaN(parsed.getTime())) return iso;
  return DATE_TIME.format(parsed);
}

/** `3` → `"3 years"`, `1` → `"1 year"`. */
export function formatYears(years: number): string {
  return `${years} ${years === 1 ? 'year' : 'years'}`;
}

/** `snake_case_code` → `"Snake case code"`, for warning codes and LLM reasons. */
export function humanizeCode(code: string): string {
  const spaced = code.replace(/[_-]+/g, ' ').trim().toLowerCase();
  if (spaced.length === 0) return code;
  return spaced.charAt(0).toUpperCase() + spaced.slice(1);
}
