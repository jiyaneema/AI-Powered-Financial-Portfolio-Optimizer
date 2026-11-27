import { HiOutlineCalendarDays } from 'react-icons/hi2';
import type { DataWindow } from '@/lib/types';
import { formatLongDate, formatTimestamp } from '@/lib/format';

interface DataWindowNoteProps {
  readonly dataWindow: DataWindow;
  readonly generatedAt: string;
  readonly requestId: string;
}

/**
 * The estimation sample behind every chart below it (SPEC §1, §7).
 *
 * Sits immediately above the chart grid so no reader can mistake a five-year
 * sample for a universal truth.
 */
export default function DataWindowNote({
  dataWindow,
  generatedAt,
  requestId,
}: DataWindowNoteProps) {
  return (
    <div className="flex flex-col gap-2 rounded-card border border-edge bg-surface-sunken/60 px-4 py-3 text-xs leading-5 text-ink-muted sm:flex-row sm:items-center sm:justify-between">
      <p className="flex items-start gap-2">
        <HiOutlineCalendarDays className="mt-0.5 h-4 w-4 shrink-0 text-brand-300" aria-hidden="true" />
        <span>
          Estimated from{' '}
          <span className="font-semibold text-ink">
            {dataWindow.trading_days.toLocaleString('en-US')} trading days
          </span>{' '}
          ({dataWindow.lookback_years}-year lookback), {formatLongDate(dataWindow.start)} to{' '}
          {formatLongDate(dataWindow.end)}.
        </span>
      </p>
      <p className="shrink-0 font-mono text-[0.68rem] text-ink-faint">
        {formatTimestamp(generatedAt)} · {requestId}
      </p>
    </div>
  );
}
