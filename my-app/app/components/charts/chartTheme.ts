/**
 * Shared recharts presentation constants.
 *
 * Six charts means six chances to drift on tick colour, grid opacity and
 * tooltip chrome. They all read from here instead.
 */

export const AXIS_TICK = {
  fill: 'var(--color-ink-faint)',
  fontSize: 11,
} as const;

export const AXIS_LINE = { stroke: 'var(--color-edge-strong)' } as const;

export const GRID_STROKE = 'rgba(148, 163, 184, 0.14)';

export const TOOLTIP_CONTENT_STYLE = {
  background: 'var(--color-surface-raised)',
  border: '1px solid var(--color-edge-strong)',
  borderRadius: '0.75rem',
  boxShadow: 'var(--shadow-card)',
  fontSize: '0.8125rem',
  padding: '0.625rem 0.75rem',
} as const;

export const TOOLTIP_LABEL_STYLE = {
  color: 'var(--color-ink-muted)',
  fontSize: '0.6875rem',
  letterSpacing: '0.1em',
  textTransform: 'uppercase',
  marginBottom: '0.25rem',
} as const;

export const TOOLTIP_ITEM_STYLE = { color: 'var(--color-ink)' } as const;

/** Uniform chart heights: compact on phones, taller once there is room. */
export const CHART_HEIGHT = 300;
export const CHART_HEIGHT_TALL = 340;
