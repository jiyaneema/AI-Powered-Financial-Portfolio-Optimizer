import { HiOutlineChartBarSquare, HiOutlineCpuChip, HiOutlineScale } from 'react-icons/hi2';

interface Highlight {
  readonly title: string;
  readonly copy: string;
}

const HIGHLIGHTS: readonly Highlight[] = [
  {
    title: 'Markowitz, honestly',
    copy: 'Mean-variance optimization over a fixed nine-asset universe, so the frontier and the correlation matrix stay comparable between runs.',
  },
  {
    title: 'Ledoit–Wolf shrinkage',
    copy: 'The covariance matrix is shrunk toward a constant-correlation target, which is what keeps two 0.93-correlated holdings from fighting each other.',
  },
  {
    title: 'Black–Litterman returns',
    copy: 'Expected returns come from reverse-optimizing a market-weight prior, not from five noisy years of historical means.',
  },
];

/**
 * The idle state. Invites the first run and explains what is about to happen,
 * rather than showing an empty rectangle or placeholder numbers.
 */
export default function EmptyState() {
  return (
    <div className="panel flex flex-col gap-6 p-6 sm:p-8">
      <div className="flex items-start gap-4">
        <span className="brand-gradient-soft flex h-12 w-12 shrink-0 items-center justify-center rounded-tile border border-edge text-brand-300">
          <HiOutlineChartBarSquare className="h-6 w-6" aria-hidden="true" />
        </span>
        <div>
          <h2 className="text-xl font-semibold tracking-tight text-ink sm:text-2xl">
            Nothing is on screen yet — and that is deliberate
          </h2>
          <p className="mt-2 max-w-prose text-sm leading-7 text-ink-muted">
            This dashboard never shows a number it did not get from the optimizer, so there are no
            sample charts to admire. Fill in the four inputs and every panel below fills with the
            real solved portfolio: allocation, frontier, simulated outcomes, realized backtest,
            correlations and risk decomposition.
          </p>
        </div>
      </div>

      <ul className="grid gap-3 sm:grid-cols-3">
        {HIGHLIGHTS.map((highlight) => (
          <li key={highlight.title} className="tile flex flex-col gap-2 p-4">
            <h3 className="text-sm font-semibold text-ink">{highlight.title}</h3>
            <p className="text-xs leading-6 text-ink-muted">{highlight.copy}</p>
          </li>
        ))}
      </ul>

      <div className="flex flex-col gap-3 sm:flex-row">
        <p className="tile flex flex-1 items-start gap-3 p-4 text-xs leading-6 text-ink-muted">
          <HiOutlineScale className="mt-0.5 h-4 w-4 shrink-0 text-brand-300" aria-hidden="true" />
          Your risk tolerance and horizon are treated as a mandate: they constrain the opportunity
          set, they do not change the universe.
        </p>
        <p className="tile flex flex-1 items-start gap-3 p-4 text-xs leading-6 text-ink-muted">
          <HiOutlineCpuChip className="mt-0.5 h-4 w-4 shrink-0 text-accent-300" aria-hidden="true" />
          The language model only narrates the result. It is handed finished numbers and cannot
          move a single weight.
        </p>
      </div>
    </div>
  );
}
