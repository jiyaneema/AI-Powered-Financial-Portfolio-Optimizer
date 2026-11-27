import type { ReactNode } from 'react';

export interface ChartCaption {
  readonly label: string;
  readonly value: string;
  readonly hint?: string;
}

interface ChartFrameProps {
  readonly eyebrow: string;
  readonly title: string;
  readonly description: string;
  readonly children: ReactNode;
  /** Numbers that belong with the chart, rendered as a definition list. */
  readonly captions?: readonly ChartCaption[];
  /**
   * Screen-reader alternative. Pass a `<table>` of the plotted values; it is
   * visually hidden but fully readable, which beats an `aria-label` summary for
   * anything with more than a handful of data points.
   */
  readonly dataTable?: ReactNode;
  readonly className?: string;
}

/**
 * Chart chrome: heading, description, captions, and the accessible text
 * alternative. Keeps every chart component focused on plotting.
 */
export default function ChartFrame({
  eyebrow,
  title,
  description,
  children,
  captions,
  dataTable,
  className = '',
}: ChartFrameProps) {
  return (
    <section className={`panel flex flex-col gap-5 p-5 sm:p-6 ${className}`}>
      <header>
        <p className="eyebrow">{eyebrow}</p>
        <h3 className="mt-2 text-lg font-semibold tracking-tight text-ink sm:text-xl">{title}</h3>
        <p className="mt-2 max-w-prose text-sm leading-6 text-ink-muted">{description}</p>
      </header>

      <div className="min-w-0">{children}</div>

      {captions !== undefined && captions.length > 0 && (
        <dl className="grid grid-cols-2 gap-3 sm:grid-cols-3">
          {captions.map((caption) => (
            <div key={caption.label} className="tile px-3 py-2.5">
              <dt className="text-[0.7rem] font-medium uppercase tracking-[0.14em] text-ink-faint">
                {caption.label}
              </dt>
              <dd className="mt-1 font-mono text-base font-semibold text-ink">{caption.value}</dd>
              {caption.hint !== undefined && (
                <p className="mt-1 text-xs leading-5 text-ink-faint">{caption.hint}</p>
              )}
            </div>
          ))}
        </dl>
      )}

      {dataTable !== undefined && <div className="sr-only">{dataTable}</div>}
    </section>
  );
}
