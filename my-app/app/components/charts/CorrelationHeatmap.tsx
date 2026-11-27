'use client';

import type { CorrelationMatrix } from '@/lib/types';
import { formatRatio } from '@/lib/format';
import { buildTickerColorMap, correlationFill, correlationTextColor, NEUTRAL_SERIES } from '@/lib/palette';
import ChartFrame from '../ui/ChartFrame';

interface CorrelationHeatmapProps {
  readonly matrix: CorrelationMatrix;
  /** Canonical order from `tickers[]`, used for the colour mapping. */
  readonly tickers: readonly string[];
}

const LEGEND_STOPS: readonly number[] = [-1, -0.5, 0, 0.5, 1];

/**
 * 9×9 correlation grid from the shrunk covariance (SPEC §6).
 *
 * Built with CSS grid rather than a charting library so every cell can carry
 * its own number legibly. Cool cells are the diversifying pairs; warm cells are
 * the ones that move together.
 */
export default function CorrelationHeatmap({ matrix, tickers }: CorrelationHeatmapProps) {
  const labels = matrix.tickers;
  const colors = buildTickerColorMap(tickers);
  const columnTemplate = `3.5rem repeat(${labels.length}, minmax(2.5rem, 1fr))`;

  return (
    <ChartFrame
      eyebrow="Co-movement"
      title="Correlation matrix"
      description="Pairwise correlation of daily returns, taken from the shrunk covariance matrix the optimizer actually used. Teal pairs diversify each other; red pairs do not."
      dataTable={
        <table>
          <caption>Correlation matrix of daily returns</caption>
          <thead>
            <tr>
              <th scope="col">Ticker</th>
              {labels.map((label) => (
                <th key={label} scope="col">
                  {label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {labels.map((rowLabel, rowIndex) => (
              <tr key={rowLabel}>
                <th scope="row">{rowLabel}</th>
                {labels.map((columnLabel, columnIndex) => (
                  <td key={columnLabel}>
                    {formatRatio(matrix.values[rowIndex]?.[columnIndex] ?? 0)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      }
    >
      <div className="-mx-1 overflow-x-auto px-1 pb-1">
        <div className="min-w-[32rem]">
          <div className="grid gap-1" style={{ gridTemplateColumns: columnTemplate }}>
            <span aria-hidden="true" />
            {labels.map((label) => (
              <span
                key={`col-${label}`}
                className="pb-1 text-center font-mono text-[0.7rem] font-semibold"
                style={{ color: colors.get(label) ?? NEUTRAL_SERIES }}
                aria-hidden="true"
              >
                {label}
              </span>
            ))}

            {labels.map((rowLabel, rowIndex) => (
              <div key={`row-${rowLabel}`} className="col-span-full grid gap-1" style={{ gridTemplateColumns: columnTemplate }}>
                <span
                  className="flex items-center font-mono text-[0.7rem] font-semibold"
                  style={{ color: colors.get(rowLabel) ?? NEUTRAL_SERIES }}
                  aria-hidden="true"
                >
                  {rowLabel}
                </span>
                {labels.map((columnLabel, columnIndex) => {
                  const value = matrix.values[rowIndex]?.[columnIndex] ?? 0;
                  return (
                    <span
                      key={`${rowLabel}-${columnLabel}`}
                      title={`${rowLabel} vs ${columnLabel}: ${formatRatio(value)}`}
                      className="flex h-9 items-center justify-center rounded-[0.3rem] font-mono text-[0.68rem] tabular-nums"
                      style={{
                        background: correlationFill(value),
                        color: correlationTextColor(value),
                      }}
                      aria-hidden="true"
                    >
                      {formatRatio(value)}
                    </span>
                  );
                })}
              </div>
            ))}
          </div>

          <div className="mt-4 flex items-center gap-3" aria-hidden="true">
            <span className="text-[0.7rem] uppercase tracking-[0.14em] text-ink-faint">
              Diversifying
            </span>
            <div className="flex flex-1 gap-1">
              {LEGEND_STOPS.map((stop) => (
                <span
                  key={stop}
                  className="h-2 flex-1 rounded-full"
                  style={{ background: correlationFill(stop) }}
                />
              ))}
            </div>
            <span className="text-[0.7rem] uppercase tracking-[0.14em] text-ink-faint">
              Moves together
            </span>
          </div>
        </div>
      </div>
    </ChartFrame>
  );
}
