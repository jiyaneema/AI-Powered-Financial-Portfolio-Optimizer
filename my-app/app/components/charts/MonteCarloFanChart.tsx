'use client';

import {
  Area,
  CartesianGrid,
  ComposedChart,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import type { MonteCarlo } from '@/lib/types';
import {
  formatCompactCurrency,
  formatCurrency,
  formatPercent,
  formatYears,
} from '@/lib/format';
import { monteCarloBands } from '@/lib/derive';
import ChartFrame from '../ui/ChartFrame';
import {
  AXIS_LINE,
  AXIS_TICK,
  CHART_HEIGHT_TALL,
  GRID_STROKE,
  TOOLTIP_CONTENT_STYLE,
  TOOLTIP_ITEM_STYLE,
  TOOLTIP_LABEL_STYLE,
} from './chartTheme';

interface MonteCarloFanChartProps {
  readonly monteCarlo: MonteCarlo;
}

const BAND_COLOR = 'var(--color-chart-1)';

const YEAR_TICK_SEGMENTS = 5;

/** Whole-year ticks in `[0, maxYear]`; a number axis would otherwise label decimal years. */
function yearTicks(maxYear: number): number[] {
  if (maxYear <= 0) return [0];
  const step = Math.max(1, Math.ceil(maxYear / YEAR_TICK_SEGMENTS));
  const ticks: number[] = [];
  for (let year = 0; year <= maxYear; year += step) ticks.push(year);
  if (ticks[ticks.length - 1] !== maxYear) ticks.push(maxYear);
  return ticks;
}

/**
 * Annual percentile fan from `monte_carlo` (SPEC §6).
 *
 * The p10–p90 and p25–p75 bands are drawn as stacked areas over a transparent
 * p10 base, which is why the row shape carries inter-percentile deltas rather
 * than the raw percentiles — a rendering detail, not a change to the numbers.
 */
export default function MonteCarloFanChart({ monteCarlo }: MonteCarloFanChartProps) {
  const bands = monteCarloBands(monteCarlo);
  const rows = bands.map((band) => ({
    year: band.year,
    base: band.p10,
    bandLow: Math.max(0, band.p25 - band.p10),
    bandMid: Math.max(0, band.p75 - band.p25),
    bandHigh: Math.max(0, band.p90 - band.p75),
    p10: band.p10,
    p50: band.p50,
    p90: band.p90,
  }));

  const terminal = monteCarlo.terminal_values;
  const maxYear = rows.reduce((highest, row) => Math.max(highest, row.year), 0);
  const ticks = yearTicks(maxYear);

  return (
    <ChartFrame
      eyebrow="Forward simulation"
      title="Monte Carlo outcome range"
      description={`${monteCarlo.simulations.toLocaleString('en-US')} simulated paths over ${formatYears(monteCarlo.horizon_years)}, seeded from your inputs so the same request always draws the same chart. The dark band is the middle 50% of outcomes; the pale band spans the 10th to 90th percentile.`}
      captions={[
        {
          label: 'Probability of loss',
          value: formatPercent(monteCarlo.probability_of_loss),
          hint: 'Share of paths ending below the amount invested.',
        },
        { label: 'Terminal p10', value: formatCurrency(terminal.p10), hint: 'Pessimistic case.' },
        { label: 'Terminal p50', value: formatCurrency(terminal.p50), hint: 'Median case.' },
        { label: 'Terminal p90', value: formatCurrency(terminal.p90), hint: 'Optimistic case.' },
      ]}
      dataTable={
        <table>
          <caption>Simulated portfolio value percentiles by year</caption>
          <thead>
            <tr>
              <th scope="col">Year</th>
              <th scope="col">p10</th>
              <th scope="col">p25</th>
              <th scope="col">p50</th>
              <th scope="col">p75</th>
              <th scope="col">p90</th>
            </tr>
          </thead>
          <tbody>
            {bands.map((band) => (
              <tr key={band.year}>
                <th scope="row">{band.year}</th>
                <td>{formatCurrency(band.p10)}</td>
                <td>{formatCurrency(band.p25)}</td>
                <td>{formatCurrency(band.p50)}</td>
                <td>{formatCurrency(band.p75)}</td>
                <td>{formatCurrency(band.p90)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      }
    >
      <div style={{ height: CHART_HEIGHT_TALL }}>
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart data={rows} margin={{ top: 12, right: 14, bottom: 28, left: 4 }}>
            <CartesianGrid stroke={GRID_STROKE} strokeDasharray="3 3" />
            <XAxis
              dataKey="year"
              type="number"
              domain={[0, maxYear]}
              ticks={ticks}
              allowDecimals={false}
              allowDataOverflow
              tickFormatter={(value: number) => String(value)}
              tick={AXIS_TICK}
              axisLine={AXIS_LINE}
              tickLine={false}
              label={{
                value: 'YEARS FROM TODAY',
                position: 'insideBottom',
                offset: -16,
                fill: 'var(--color-ink-muted)',
                fontSize: 11,
              }}
            />
            <YAxis
              tickFormatter={(value: number) => formatCompactCurrency(value)}
              tick={AXIS_TICK}
              axisLine={AXIS_LINE}
              tickLine={false}
              width={62}
            />
            <Tooltip
              contentStyle={TOOLTIP_CONTENT_STYLE}
              labelStyle={TOOLTIP_LABEL_STYLE}
              itemStyle={TOOLTIP_ITEM_STYLE}
              labelFormatter={(label) => `Year ${String(label)}`}
              formatter={(value) =>
                typeof value === 'number' ? formatCurrency(value) : String(value)
              }
            />
            <Area
              dataKey="base"
              stackId="fan"
              stroke="none"
              fill="none"
              tooltipType="none"
              isAnimationActive={false}
            />
            <Area
              dataKey="bandLow"
              stackId="fan"
              stroke="none"
              fill={BAND_COLOR}
              fillOpacity={0.12}
              tooltipType="none"
              isAnimationActive={false}
            />
            <Area
              dataKey="bandMid"
              stackId="fan"
              stroke="none"
              fill={BAND_COLOR}
              fillOpacity={0.26}
              tooltipType="none"
              isAnimationActive={false}
            />
            <Area
              dataKey="bandHigh"
              stackId="fan"
              stroke="none"
              fill={BAND_COLOR}
              fillOpacity={0.12}
              tooltipType="none"
              isAnimationActive={false}
            />
            <Line
              dataKey="p90"
              name="90th percentile"
              stroke={BAND_COLOR}
              strokeOpacity={0.5}
              strokeWidth={1}
              strokeDasharray="5 4"
              dot={false}
              isAnimationActive={false}
            />
            <Line
              dataKey="p50"
              name="Median outcome"
              stroke="var(--color-brand-300)"
              strokeWidth={2.25}
              dot={false}
              isAnimationActive={false}
            />
            <Line
              dataKey="p10"
              name="10th percentile"
              stroke={BAND_COLOR}
              strokeOpacity={0.5}
              strokeWidth={1}
              strokeDasharray="5 4"
              dot={false}
              isAnimationActive={false}
            />
          </ComposedChart>
        </ResponsiveContainer>
      </div>
    </ChartFrame>
  );
}
