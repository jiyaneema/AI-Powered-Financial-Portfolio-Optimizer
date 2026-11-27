'use client';

import {
  CartesianGrid,
  LabelList,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
  ZAxis,
} from 'recharts';
import type { TooltipContentProps } from 'recharts';
import type { FrontierPoint } from '@/lib/types';
import { formatPercent, formatRatio } from '@/lib/format';
import { NEUTRAL_SERIES, PORTFOLIO_SERIES } from '@/lib/palette';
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

interface EfficientFrontierChartProps {
  readonly frontier: readonly FrontierPoint[];
  readonly optimalPoint: FrontierPoint;
}

interface FrontierDatum extends FrontierPoint {
  readonly label?: string;
}

function paddedDomain(values: readonly number[]): [number, number] {
  if (values.length === 0) return [0, 1];
  const min = Math.min(...values);
  const max = Math.max(...values);
  const pad = Math.max((max - min) * 0.12, 0.005);
  return [Math.max(0, min - pad), max + pad];
}

function isFrontierDatum(value: unknown): value is FrontierDatum {
  if (typeof value !== 'object' || value === null) return false;
  const candidate = value as Record<string, unknown>;
  return (
    typeof candidate.volatility === 'number' &&
    typeof candidate.expected_return === 'number' &&
    typeof candidate.sharpe_ratio === 'number'
  );
}

/**
 * Scatter tooltips key off the axis `dataKey`s, so the default content prints raw
 * field names and repeats them once per overlapping series. This prints the hovered
 * portfolio once, with readable labels.
 */
function FrontierTooltip({ active, payload }: TooltipContentProps<number, string>) {
  if (active !== true) return null;
  const datum = payload?.[0]?.payload;
  if (!isFrontierDatum(datum)) return null;

  const rows: readonly { readonly label: string; readonly value: string }[] = [
    { label: 'Annual volatility', value: formatPercent(datum.volatility, 2) },
    { label: 'Expected return', value: formatPercent(datum.expected_return, 2) },
    { label: 'Sharpe ratio', value: formatRatio(datum.sharpe_ratio) },
  ];

  return (
    <div style={TOOLTIP_CONTENT_STYLE}>
      <p style={TOOLTIP_LABEL_STYLE}>{datum.label ?? 'Frontier portfolio'}</p>
      <dl className="m-0 flex flex-col gap-0.5">
        {rows.map((row) => (
          <div key={row.label} className="flex items-baseline justify-between gap-6">
            <dt className="text-ink-muted">{row.label}</dt>
            <dd className="m-0 font-mono font-semibold text-ink">{row.value}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}

/**
 * The 40-point frontier (SPEC §6) with the solved portfolio marked.
 *
 * Both axes are the same quantities the optimizer worked in: annualised
 * volatility on x, expected annual return on y.
 */
export default function EfficientFrontierChart({
  frontier,
  optimalPoint,
}: EfficientFrontierChartProps) {
  const curve = [...frontier]
    .map((point) => ({ ...point }))
    .sort((left, right) => left.volatility - right.volatility);

  const optimal: FrontierDatum[] = [{ ...optimalPoint, label: 'Your portfolio' }];

  const xDomain = paddedDomain([...curve.map((p) => p.volatility), optimalPoint.volatility]);
  const yDomain = paddedDomain([...curve.map((p) => p.expected_return), optimalPoint.expected_return]);

  return (
    <ChartFrame
      eyebrow="Opportunity set"
      title="Efficient frontier"
      description="Every point is a portfolio that is optimal for its own level of risk, solved under the same constraints your profile received. Yours is the starred one."
      captions={[
        { label: 'Your volatility', value: formatPercent(optimalPoint.volatility) },
        { label: 'Your expected return', value: formatPercent(optimalPoint.expected_return) },
        { label: 'Your Sharpe', value: formatRatio(optimalPoint.sharpe_ratio) },
      ]}
      dataTable={
        <table>
          <caption>Efficient frontier points</caption>
          <thead>
            <tr>
              <th scope="col">Volatility</th>
              <th scope="col">Expected return</th>
              <th scope="col">Sharpe ratio</th>
            </tr>
          </thead>
          <tbody>
            {curve.map((point) => (
              <tr key={`${point.volatility}-${point.expected_return}`}>
                <td>{formatPercent(point.volatility, 2)}</td>
                <td>{formatPercent(point.expected_return, 2)}</td>
                <td>{formatRatio(point.sharpe_ratio)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      }
    >
      <div
        style={{ height: CHART_HEIGHT }}
        role="img"
        aria-label={`Efficient frontier of ${curve.length} optimal portfolios. Your portfolio sits at ${formatPercent(optimalPoint.volatility)} annual volatility and ${formatPercent(optimalPoint.expected_return)} expected annual return, a Sharpe ratio of ${formatRatio(optimalPoint.sharpe_ratio)}.`}
      >
        <ResponsiveContainer width="100%" height="100%">
          <ScatterChart margin={{ top: 16, right: 18, bottom: 28, left: 4 }}>
            <CartesianGrid stroke={GRID_STROKE} strokeDasharray="3 3" />
            <XAxis
              type="number"
              dataKey="volatility"
              domain={xDomain}
              tickFormatter={(value: number) => formatPercent(value, 1)}
              tick={AXIS_TICK}
              axisLine={AXIS_LINE}
              tickLine={false}
              label={{
                value: 'ANNUAL VOLATILITY',
                position: 'insideBottom',
                offset: -16,
                fill: 'var(--color-ink-muted)',
                fontSize: 11,
              }}
            />
            <YAxis
              type="number"
              dataKey="expected_return"
              domain={yDomain}
              tickFormatter={(value: number) => formatPercent(value, 1)}
              tick={AXIS_TICK}
              axisLine={AXIS_LINE}
              tickLine={false}
              width={52}
            />
            <ZAxis range={[36, 36]} />
            <Tooltip content={FrontierTooltip} cursor={{ strokeDasharray: '3 3' }} />
            <Scatter
              name="Efficient frontier"
              data={curve}
              fill={NEUTRAL_SERIES}
              fillOpacity={0.55}
              line={{ stroke: NEUTRAL_SERIES, strokeWidth: 1.5, strokeOpacity: 0.6 }}
              lineType="joint"
              shape="circle"
              isAnimationActive={false}
            />
            <Scatter
              name="Your portfolio"
              data={optimal}
              fill={PORTFOLIO_SERIES}
              shape="star"
              isAnimationActive={false}
            >
              <LabelList
                dataKey="label"
                position="right"
                offset={12}
                fill="var(--color-brand-200)"
                fontSize={11}
              />
            </Scatter>
          </ScatterChart>
        </ResponsiveContainer>
      </div>
    </ChartFrame>
  );
}
