'use client';

import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip } from 'recharts';
import type { Allocation } from '@/lib/types';
import { formatCurrency, formatCurrencyCents, formatPercentPoints } from '@/lib/format';
import { buildTickerColorMap, NEUTRAL_SERIES } from '@/lib/palette';
import { fundedAllocation, totalInvested } from '@/lib/derive';
import ChartFrame from '../ui/ChartFrame';
import { TOOLTIP_CONTENT_STYLE, TOOLTIP_ITEM_STYLE, TOOLTIP_LABEL_STYLE } from './chartTheme';

interface AllocationDonutProps {
  readonly allocation: readonly Allocation[];
  readonly tickers: readonly string[];
}

/**
 * `allocation[]` as a donut. Slice size is `weight_pct` exactly as the server
 * rounded it (SPEC §4), never re-derived from `weight`.
 */
export default function AllocationDonut({ allocation, tickers }: AllocationDonutProps) {
  const funded = fundedAllocation(allocation);
  const colors = buildTickerColorMap(tickers);
  const total = totalInvested(allocation);

  return (
    <ChartFrame
      eyebrow="Allocation"
      title="Where the money goes"
      description="Dollar amounts and percentages are rendered exactly as the optimizer rounded them, so the slices sum to 100% and the amounts sum to your deposit to the cent."
      dataTable={
        <table>
          <caption>Portfolio allocation by ticker</caption>
          <thead>
            <tr>
              <th scope="col">Ticker</th>
              <th scope="col">Name</th>
              <th scope="col">Weight</th>
              <th scope="col">Amount</th>
            </tr>
          </thead>
          <tbody>
            {funded.map((entry) => (
              <tr key={entry.ticker}>
                <th scope="row">{entry.ticker}</th>
                <td>{entry.name}</td>
                <td>{formatPercentPoints(entry.weight_pct)}</td>
                <td>{formatCurrencyCents(entry.amount)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      }
    >
      <div className="grid gap-6 lg:grid-cols-[minmax(0,15rem)_minmax(0,1fr)] lg:items-center">
        <div className="relative mx-auto aspect-square w-full max-w-[15rem]">
          <ResponsiveContainer width="100%" height="100%">
            <PieChart>
              <Pie
                data={funded.map((entry) => ({ ...entry }))}
                dataKey="weight_pct"
                nameKey="ticker"
                innerRadius="64%"
                outerRadius="94%"
                paddingAngle={1.5}
                stroke="var(--color-canvas)"
                strokeWidth={2}
                isAnimationActive={false}
              >
                {funded.map((entry) => (
                  <Cell key={entry.ticker} fill={colors.get(entry.ticker) ?? NEUTRAL_SERIES} />
                ))}
              </Pie>
              <Tooltip
                contentStyle={TOOLTIP_CONTENT_STYLE}
                labelStyle={TOOLTIP_LABEL_STYLE}
                itemStyle={TOOLTIP_ITEM_STYLE}
                formatter={(value) =>
                  typeof value === 'number' ? formatPercentPoints(value) : String(value)
                }
              />
            </PieChart>
          </ResponsiveContainer>

          <div
            className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center text-center"
            aria-hidden="true"
          >
            <span className="text-[0.65rem] font-medium uppercase tracking-[0.18em] text-ink-faint">
              Invested
            </span>
            <span className="mt-1 font-mono text-xl font-semibold text-ink sm:text-2xl">
              {formatCurrency(total)}
            </span>
            <span className="mt-1 text-xs text-ink-faint">
              {funded.length} of {tickers.length} holdings
            </span>
          </div>
        </div>

        <ul className="flex flex-col gap-1.5">
          {funded.map((entry) => (
            <li
              key={entry.ticker}
              className="flex items-center gap-3 rounded-chip px-2 py-1.5 transition-colors hover:bg-surface-raised/60"
            >
              <span
                className="h-2.5 w-2.5 shrink-0 rounded-full"
                style={{ background: colors.get(entry.ticker) ?? NEUTRAL_SERIES }}
                aria-hidden="true"
              />
              <span className="w-12 shrink-0 font-mono text-sm font-semibold text-ink">
                {entry.ticker}
              </span>
              <span className="min-w-0 flex-1 truncate text-sm text-ink-muted">{entry.name}</span>
              <span className="shrink-0 font-mono text-sm font-semibold text-ink">
                {formatPercentPoints(entry.weight_pct)}
              </span>
              <span className="hidden w-24 shrink-0 text-right font-mono text-sm text-ink-muted sm:block">
                {formatCurrencyCents(entry.amount)}
              </span>
            </li>
          ))}
        </ul>
      </div>
    </ChartFrame>
  );
}
