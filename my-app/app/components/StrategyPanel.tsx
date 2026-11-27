import type { HorizonBucket, OptimizeRequest, Strategy } from '@/lib/types';
import { formatPercent, formatYears, humanizeCode } from '@/lib/format';
import Panel, { PanelHeader } from './ui/Panel';

interface StrategyPanelProps {
  readonly strategy: Strategy;
  readonly inputs: OptimizeRequest;
}

const HORIZON_LABELS: Record<HorizonBucket, string> = {
  short: 'Short (1–3 years)',
  medium_short: 'Medium-short (4–7 years)',
  medium: 'Medium (8–15 years)',
  long: 'Long (16–25 years)',
  very_long: 'Very long (26–50 years)',
};

interface Constraint {
  readonly label: string;
  readonly value: string;
  readonly meaning: string;
}

function buildConstraints(strategy: Strategy): readonly Constraint[] {
  return [
    {
      label: 'Equity floor',
      value: formatPercent(strategy.equity_floor),
      meaning: 'Least that may sit in stocks.',
    },
    {
      label: 'Equity cap',
      value: formatPercent(strategy.equity_cap),
      meaning: 'Most that may sit in stocks.',
    },
    {
      label: 'Per-asset max',
      value: formatPercent(strategy.per_asset_max),
      meaning: 'No single ticker may exceed this.',
    },
    {
      label: 'Alternatives cap',
      value: formatPercent(strategy.alts_cap),
      meaning: 'Combined ceiling for gold and real estate.',
    },
    {
      label: 'Volatility cap',
      value: strategy.vol_cap === null ? 'None' : formatPercent(strategy.vol_cap),
      meaning:
        strategy.vol_cap === null
          ? 'This objective maximises risk-adjusted return instead of budgeting risk.'
          : 'Annual volatility the solver was not allowed to exceed.',
    },
  ];
}

/**
 * The mandate the optimizer solved under, straight from `strategy` (SPEC §3).
 *
 * This is the show-your-reasoning artifact: it lets a reader check that the
 * allocation respects the constraints the risk profile and horizon implied.
 */
export default function StrategyPanel({ strategy, inputs }: StrategyPanelProps) {
  const constraints = buildConstraints(strategy);

  return (
    <Panel>
      <PanelHeader
        eyebrow="Mandate"
        title="How this was solved"
        description="Your profile does not change what the market contains — it constrains which parts of it the optimizer may use. These are the exact bounds it worked inside."
      />

      <dl className="flex flex-col divide-y divide-edge">
        <div className="flex flex-wrap items-baseline justify-between gap-2 pb-3">
          <dt className="text-sm text-ink-muted">Objective</dt>
          <dd className="text-sm font-semibold text-ink">{humanizeCode(strategy.objective)}</dd>
        </div>
        <div className="flex flex-wrap items-baseline justify-between gap-2 py-3">
          <dt className="text-sm text-ink-muted">Risk tolerance</dt>
          <dd className="text-sm font-semibold capitalize text-ink">{inputs.risk_tolerance}</dd>
        </div>
        <div className="flex flex-wrap items-baseline justify-between gap-2 py-3">
          <dt className="text-sm text-ink-muted">Horizon bucket</dt>
          <dd className="text-sm font-semibold text-ink">
            {HORIZON_LABELS[strategy.horizon_bucket]}
          </dd>
        </div>
        <div className="flex flex-wrap items-baseline justify-between gap-2 pt-3">
          <dt className="text-sm text-ink-muted">Stated horizon</dt>
          <dd className="text-sm font-semibold text-ink">{formatYears(inputs.time_horizon)}</dd>
        </div>
      </dl>

      <dl className="mt-5 grid grid-cols-1 gap-3 sm:grid-cols-2">
        {constraints.map((constraint) => (
          <div key={constraint.label} className="tile p-3.5">
            <dt className="text-[0.7rem] font-medium uppercase tracking-[0.14em] text-ink-faint">
              {constraint.label}
            </dt>
            <dd className="mt-1 font-mono text-lg font-semibold text-ink">{constraint.value}</dd>
            <p className="mt-1 text-xs leading-5 text-ink-muted">{constraint.meaning}</p>
          </div>
        ))}
      </dl>

      <p className="mt-5 rounded-chip border border-edge bg-canvas-deep/50 p-3 text-xs leading-5 text-ink-muted">
        <span className="font-semibold text-ink">Your goal:</span> {inputs.goal}
      </p>
    </Panel>
  );
}
