'use client';

import {
  Bar,
  BarChart,
  Cell,
  LabelList,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import type { RiskContribution } from '@/lib/types';
import { formatPercent } from '@/lib/format';
import { buildTickerColorMap, NEUTRAL_SERIES } from '@/lib/palette';
import { sortedRiskContribution } from '@/lib/derive';
import ChartFrame from '../ui/ChartFrame';
import {
  AXIS_TICK,
  TOOLTIP_CONTENT_STYLE,
  TOOLTIP_ITEM_STYLE,
  TOOLTIP_LABEL_STYLE,
} from './chartTheme';

interface RiskContributionBarsProps {
  readonly contributions: readonly RiskContribution[];
  readonly tickers: readonly string[];
}

const ROW_HEIGHT = 30;

/**
 * `risk_contribution[]` (SPEC §5) sorted largest first.
 *
 * Each value is that holding's share of total portfolio *variance*, so the bars
 * sum to 100%. A holding can be small by weight and large here — that gap is
 * the whole point of the chart.
 */
export default function RiskContributionBars({
  contributions,
  tickers,
}: RiskContributionBarsProps) {
  const ranked = sortedRiskContribution(contributions).map((entry) => ({ ...entry }));
  const rows = ranked.filter((entry) => entry.contribution > 0);
  const colors = buildTickerColorMap(tickers);
  const height = Math.max(rows.length * ROW_HEIGHT + 36, 200);
  const top = rows[0];
  const unfunded = ranked.length - rows.length;

  return (
    <ChartFrame
      eyebrow="Risk decomposition"
      title="Who carries the risk"
      description={`Share of total portfolio variance contributed by each holding. Compare it with the allocation donut: a holding whose risk share exceeds its dollar share is doing more damage than it looks.${unfunded > 0 ? ` The other ${unfunded} of the ${ranked.length} assets in the universe contribute none, because the optimizer gave them no weight.` : ''}`}
      captions={
        top === undefined
          ? undefined
          : [
              { label: 'Largest risk source', value: top.ticker },
              { label: 'Its share of variance', value: formatPercent(top.contribution) },
              {
                label: 'Holdings carrying risk',
                value: `${rows.length} of ${ranked.length}`,
                hint: 'Only funded holdings contribute variance.',
              },
            ]
      }
      dataTable={
        <table>
          <caption>Contribution to portfolio variance by ticker</caption>
          <thead>
            <tr>
              <th scope="col">Ticker</th>
              <th scope="col">Share of variance</th>
            </tr>
          </thead>
          <tbody>
            {ranked.map((row) => (
              <tr key={row.ticker}>
                <th scope="row">{row.ticker}</th>
                <td>{formatPercent(row.contribution, 2)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      }
    >
      <div style={{ height }}>
        <ResponsiveContainer width="100%" height="100%">
          <BarChart
            data={rows}
            layout="vertical"
            margin={{ top: 4, right: 52, bottom: 4, left: 0 }}
            barCategoryGap="22%"
          >
            <XAxis
              type="number"
              dataKey="contribution"
              domain={[0, 'dataMax']}
              tickFormatter={(value: number) => formatPercent(value, 0)}
              tick={AXIS_TICK}
              axisLine={false}
              tickLine={false}
            />
            <YAxis
              type="category"
              dataKey="ticker"
              tick={AXIS_TICK}
              axisLine={false}
              tickLine={false}
              width={48}
            />
            <Tooltip
              contentStyle={TOOLTIP_CONTENT_STYLE}
              labelStyle={TOOLTIP_LABEL_STYLE}
              itemStyle={TOOLTIP_ITEM_STYLE}
              cursor={{ fill: 'rgba(148, 163, 184, 0.08)' }}
              formatter={(value) =>
                typeof value === 'number' ? formatPercent(value, 2) : String(value)
              }
            />
            <Bar dataKey="contribution" name="Share of variance" radius={[0, 4, 4, 0]} isAnimationActive={false}>
              {rows.map((row) => (
                <Cell key={row.ticker} fill={colors.get(row.ticker) ?? NEUTRAL_SERIES} />
              ))}
              <LabelList
                dataKey="contribution"
                position="right"
                offset={8}
                fill="var(--color-ink-muted)"
                fontSize={11}
                formatter={(value: React.ReactNode) =>
                  typeof value === 'number' ? formatPercent(value) : ''
                }
              />
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
    </ChartFrame>
  );
}
