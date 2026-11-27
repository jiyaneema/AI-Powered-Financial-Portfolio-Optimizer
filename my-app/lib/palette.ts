/**
 * One ticker, one colour, everywhere.
 *
 * The donut, the risk bars, the allocation table swatches and the heatmap axis
 * labels all read from this module, so SPY is the same cyan in all four. The
 * nine hues are spaced ~80° apart in the colour wheel (rather than walking it in
 * order) so that two slices which end up adjacent in the canonical ordering are
 * never neighbouring hues — that is what keeps the donut legible under
 * deuteranopia and protanopia, where hue distance collapses but lightness and
 * hue *family* do not.
 *
 * Hex values are duplicated from the `--color-chart-*` tokens in
 * `app/globals.css` because SVG `fill` attributes need a literal at render time;
 * the token is the source of truth for CSS, this array for canvas-ish surfaces.
 */
export const CHART_PALETTE: readonly string[] = [
  '#22d3ee', // cyan      — SPY
  '#a98bff', // violet    — QQQ
  '#ff7b8a', // rose      — IWM
  '#f2cb4e', // gold      — EFA
  '#3fd9a0', // emerald   — EEM
  '#6d9bff', // blue      — BND
  '#ec7fd8', // magenta   — TLT
  '#ffa552', // orange    — GLD
  '#b6de5c', // lime      — VNQ
];

/** Neutral used when a series is not ticker-scoped (benchmark lines, grids). */
export const NEUTRAL_SERIES = '#94a3b8';

/** The portfolio's own series colour in time-series charts. */
export const PORTFOLIO_SERIES = '#22d3ee';

/** The 60/40 benchmark series colour. Deliberately desaturated. */
export const BENCHMARK_SERIES = '#f1a2c7';

/**
 * Ticker → colour lookup keyed by position in the canonical `tickers[]` order.
 *
 * Built once per render pass so the donut, the risk bars and the heatmap axis
 * labels all read the same map instead of recomputing per row.
 */
export function buildTickerColorMap(tickers: readonly string[]): ReadonlyMap<string, string> {
  return new Map(tickers.map((ticker, index) => [
    ticker,
    CHART_PALETTE[index % CHART_PALETTE.length] ?? NEUTRAL_SERIES,
  ]));
}

function clamp01(value: number): number {
  if (value < 0) return 0;
  if (value > 1) return 1;
  return value;
}

/**
 * Diverging fill for a correlation cell in `[-1, 1]`.
 *
 * Cool teal for negative (the diversifying cells an interviewer should look
 * for), near-transparent slate at zero, warm amber-red for positive. Opacity
 * carries magnitude so the scale survives greyscale printing.
 */
export function correlationFill(value: number): string {
  const magnitude = clamp01(Math.abs(value));
  const alpha = 0.12 + magnitude * 0.76;
  if (value < 0) {
    return `rgba(45, 212, 191, ${alpha.toFixed(3)})`;
  }
  return `rgba(248, 113, 90, ${alpha.toFixed(3)})`;
}

/** Text colour that stays readable on top of {@link correlationFill}. */
export function correlationTextColor(value: number): string {
  return Math.abs(value) > 0.62 ? '#04101f' : '#dbe6f5';
}
