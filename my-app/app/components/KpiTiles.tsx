import type { Metrics } from '@/lib/types';
import { formatPercent, formatRatio, humanizeCode } from '@/lib/format';

interface KpiTilesProps {
  readonly metrics: Metrics;
  readonly holdingsInUniverse: number;
}

interface Kpi {
  readonly label: string;
  readonly value: string;
  readonly meaning: string;
}

/**
 * The five headline numbers, every one read from `metrics` (SPEC §5).
 *
 * Each tile carries a one-line plain-English gloss, because a Sharpe ratio with
 * no explanation is decoration, not information.
 */
function buildKpis(metrics: Metrics, holdingsInUniverse: number): readonly Kpi[] {
  return [
    {
      label: 'Expected annual return',
      value: formatPercent(metrics.expected_annual_return),
      meaning: 'What the return model expects per year on average — an estimate, never a promise.',
    },
    {
      label: 'Annual volatility',
      value: formatPercent(metrics.annual_volatility),
      meaning: 'Typical size of a yearly swing, up or down, at one standard deviation.',
    },
    {
      label: 'Sharpe ratio',
      value: formatRatio(metrics.sharpe_ratio),
      meaning: `Return earned per unit of risk, above the ${formatPercent(metrics.risk_free_rate, 2)} risk-free rate.`,
    },
    {
      label: 'Diversification score',
      value: formatPercent(metrics.diversification_score),
      meaning: 'Share of the weighted-average volatility that cancels out by holding these assets together.',
    },
    {
      label: 'Effective holdings',
      value: formatRatio(metrics.effective_holdings, 1),
      meaning: `Concentration in plain terms: as spread out as this many equal-weight positions, from a universe of ${holdingsInUniverse}.`,
    },
  ];
}

export default function KpiTiles({ metrics, holdingsInUniverse }: KpiTilesProps) {
  const kpis = buildKpis(metrics, holdingsInUniverse);

  return (
    <section aria-labelledby="kpi-heading" className="flex flex-col gap-3">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 id="kpi-heading" className="eyebrow">
          Portfolio metrics
        </h2>
        <p className="text-xs text-ink-faint">
          Risk-free rate source: {humanizeCode(metrics.risk_free_rate_source)}
        </p>
      </div>

      <dl className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-3">
        {kpis.map((kpi) => (
          <div key={kpi.label} className="tile flex flex-col gap-1.5 p-4">
            <dt className="text-xs font-medium uppercase tracking-[0.14em] text-ink-faint">
              {kpi.label}
            </dt>
            <dd className="font-mono text-2xl font-semibold tracking-tight text-ink">
              {kpi.value}
            </dd>
            <p className="text-xs leading-5 text-ink-muted">{kpi.meaning}</p>
          </div>
        ))}
      </dl>
    </section>
  );
}
