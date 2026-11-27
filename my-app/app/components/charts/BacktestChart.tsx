'use client';

import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import type { Backtest } from '@/lib/types';
import { formatMonthYear, formatRatio, formatSignedPercent } from '@/lib/format';
import { BENCHMARK_SERIES, PORTFOLIO_SERIES } from '@/lib/palette';
import ChartFrame from '../ui/ChartFrame';
import {
  AXIS_LINE,
  AXIS_TICK,
  CHART_HEIGHT,
  GRID_STROKE,
  TOOLTIP_CONTENT_STYLE,
  TOOLTIP_ITEM_STYLE,
  TOOLTIP_LABEL_STYLE,
} from './chartTheme';

interface BacktestChartProps {
  readonly backtest: Backtest;
}

function growthMultiple(value: number): string {
  return `${formatRatio(value)}×`;
}

/**
 * Realized monthly performance versus the static 60/40 benchmark (SPEC §6).
 *
 * Both series are rebased client-side to "growth of $1" by dividing every point
 * by the first point of its own series. That is a presentation choice, not a new
 * number: it makes the two paths comparable whatever base the API indexes to.
 * The headline returns in the captions come straight from the API.
 */
export default function BacktestChart({ backtest }: BacktestChartProps) {
  const first = backtest.series[0];
  const portfolioBase = first !== undefined && first.portfolio !== 0 ? first.portfolio : 1;
  const benchmarkBase = first !== undefined && first.benchmark !== 0 ? first.benchmark : 1;

  const rows = backtest.series.map((point) => ({
    date: point.date,
    portfolio: point.portfolio / portfolioBase,
    benchmark: point.benchmark / benchmarkBase,
  }));

  return (
    <ChartFrame
      eyebrow="Realized history"
      title="Backtest versus 60/40"
      description={`How these weights would have travelled through the lookback window, rebased so both paths start at $1. The benchmark is ${backtest.benchmark.label}.`}
      captions={[
        { label: 'Portfolio total return', value: formatSignedPercent(backtest.total_return) },
        {
          label: `${backtest.benchmark.ticker} total return`,
          value: formatSignedPercent(backtest.benchmark_total_return),
        },
        {
          label: 'Max drawdown',
          value: formatSignedPercent(-Math.abs(backtest.historical_max_drawdown)),
          hint: 'Deepest peak-to-trough fall actually experienced.',
        },
      ]}
      dataTable={
        <table>
          <caption>Monthly growth of $1, portfolio versus benchmark</caption>
          <thead>
            <tr>
              <th scope="col">Month</th>
              <th scope="col">Portfolio</th>
              <th scope="col">{backtest.benchmark.label}</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.date}>
                <th scope="row">{formatMonthYear(row.date)}</th>
                <td>{growthMultiple(row.portfolio)}</td>
                <td>{growthMultiple(row.benchmark)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      }
    >
      <div style={{ height: CHART_HEIGHT }}>
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={rows} margin={{ top: 12, right: 14, bottom: 4, left: 4 }}>
            <CartesianGrid stroke={GRID_STROKE} strokeDasharray="3 3" />
            <XAxis
              dataKey="date"
              tickFormatter={(value: string) => formatMonthYear(value)}
              tick={AXIS_TICK}
              axisLine={AXIS_LINE}
              tickLine={false}
              minTickGap={36}
              interval="preserveStartEnd"
            />
            <YAxis
              tickFormatter={(value: number) => growthMultiple(value)}
              tick={AXIS_TICK}
              axisLine={AXIS_LINE}
              tickLine={false}
              width={52}
              domain={['auto', 'auto']}
            />
            <Tooltip
              contentStyle={TOOLTIP_CONTENT_STYLE}
              labelStyle={TOOLTIP_LABEL_STYLE}
              itemStyle={TOOLTIP_ITEM_STYLE}
              labelFormatter={(label) => formatMonthYear(String(label))}
              formatter={(value) =>
                typeof value === 'number' ? growthMultiple(value) : String(value)
              }
            />
            <Legend
              verticalAlign="top"
              align="left"
              iconType="plainline"
              wrapperStyle={{ fontSize: '0.75rem', color: 'var(--color-ink-muted)' }}
            />
            <Line
              dataKey="portfolio"
              name="Your portfolio"
              stroke={PORTFOLIO_SERIES}
              strokeWidth={2.25}
              dot={false}
              isAnimationActive={false}
            />
            <Line
              dataKey="benchmark"
              name={backtest.benchmark.label}
              stroke={BENCHMARK_SERIES}
              strokeWidth={1.75}
              strokeDasharray="6 4"
              dot={false}
              isAnimationActive={false}
            />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </ChartFrame>
  );
}
