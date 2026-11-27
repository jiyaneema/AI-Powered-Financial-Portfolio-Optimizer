import {
  HiCheckBadge,
  HiExclamationTriangle,
  HiInformationCircle,
  HiShieldExclamation,
} from 'react-icons/hi2';
import type { DataSource, Warning } from '@/lib/types';
import { humanizeCode } from '@/lib/format';

interface DataSourceBannerProps {
  readonly dataSource: DataSource;
  readonly disclaimer: string | null;
  readonly warnings: readonly Warning[];
}

interface Tone {
  readonly label: string;
  readonly summary: string;
  readonly shell: string;
  readonly iconColor: string;
}

/**
 * SPEC §0 / §9.1 — the honesty surface.
 *
 * Any tier below `live` is reported before the numbers are, because an HTTP 200
 * only promises internal consistency, not fresh data.
 */
const TONES: Record<DataSource, Tone> = {
  live: {
    label: 'Live market data',
    summary: 'Prices were fetched from the market feed for this request.',
    shell: 'border-positive/30 bg-positive/10 text-positive',
    iconColor: 'text-positive',
  },
  cache: {
    label: 'Cached market data',
    summary: 'The live feed did not answer in time, so a recent cached pull was used. Still real prices.',
    shell: 'border-caution/35 bg-caution/10 text-caution',
    iconColor: 'text-caution',
  },
  snapshot: {
    label: 'Snapshot market data',
    summary: 'The live feed and cache were both unavailable, so the committed historical snapshot was used. Still real prices.',
    shell: 'border-caution/40 bg-caution/12 text-caution',
    iconColor: 'text-caution',
  },
  synthetic: {
    label: 'Synthetic market data',
    summary: 'No real price data could be reached. These numbers are internally consistent but describe a simulated market, not the real one.',
    shell: 'border-critical/45 bg-critical/12 text-critical',
    iconColor: 'text-critical',
  },
};

function DataSourceIcon({ dataSource, className }: { dataSource: DataSource; className: string }) {
  if (dataSource === 'live') return <HiCheckBadge className={className} aria-hidden="true" />;
  if (dataSource === 'synthetic') {
    return <HiShieldExclamation className={className} aria-hidden="true" />;
  }
  return <HiExclamationTriangle className={className} aria-hidden="true" />;
}

function WarningRow({ warning }: { warning: Warning }) {
  const isWarning = warning.severity === 'warning';
  const Icon = isWarning ? HiExclamationTriangle : HiInformationCircle;
  return (
    <li className="flex items-start gap-2.5 text-sm leading-6">
      <Icon
        className={`mt-0.5 h-4 w-4 shrink-0 ${isWarning ? 'text-caution' : 'text-brand-300'}`}
        aria-hidden="true"
      />
      <span className="min-w-0 text-ink-muted">
        <span className="font-medium text-ink">{humanizeCode(warning.code)}</span>
        {' — '}
        {warning.message}
      </span>
    </li>
  );
}

export default function DataSourceBanner({
  dataSource,
  disclaimer,
  warnings,
}: DataSourceBannerProps) {
  const tone = TONES[dataSource];
  const isDegraded = dataSource !== 'live';

  return (
    <section
      aria-label="Data provenance"
      className={`rounded-card border p-4 sm:p-5 ${tone.shell}`}
      role={dataSource === 'synthetic' ? 'alert' : undefined}
    >
      <div className="flex items-start gap-3">
        <DataSourceIcon dataSource={dataSource} className={`mt-0.5 h-5 w-5 shrink-0 ${tone.iconColor}`} />
        <div className="min-w-0 flex-1">
          <h2 className="text-sm font-semibold tracking-wide text-ink">{tone.label}</h2>
          <p className="mt-1 text-sm leading-6 text-ink-muted">{tone.summary}</p>

          {isDegraded && disclaimer !== null && disclaimer.length > 0 && (
            <p className="mt-3 rounded-chip border border-edge-strong bg-canvas-deep/60 p-3 text-sm leading-6 text-ink">
              {disclaimer}
            </p>
          )}

          {warnings.length > 0 && (
            <ul className="mt-3 flex flex-col gap-2">
              {warnings.map((warning) => (
                <WarningRow key={`${warning.code}-${warning.message}`} warning={warning} />
              ))}
            </ul>
          )}
        </div>
      </div>
    </section>
  );
}
