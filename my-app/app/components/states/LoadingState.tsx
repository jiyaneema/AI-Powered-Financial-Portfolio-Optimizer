import Spinner from '../ui/Spinner';

const STEPS: readonly string[] = [
  'Fetching five years of daily prices',
  'Shrinking the covariance matrix',
  'Reverse-optimizing expected returns',
  'Solving for your mandate and sweeping the frontier',
];

/** Loading state: a skeleton that mirrors the shape of the real result. */
export default function LoadingState() {
  return (
    <div className="flex flex-col gap-4" aria-live="polite" aria-busy="true">
      <div className="panel flex items-center gap-4 p-5">
        <Spinner className="h-6 w-6 text-brand-300" label="Optimizing your portfolio" />
        <div>
          <p className="text-sm font-semibold text-ink">Optimizing your portfolio…</p>
          <p className="mt-1 text-xs leading-5 text-ink-muted">
            {STEPS.join(' · ')}
          </p>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-3">
        {STEPS.map((step) => (
          <div key={step} className="tile h-24 animate-pulse p-4" aria-hidden="true">
            <div className="h-3 w-24 rounded-full bg-edge-strong" />
            <div className="mt-3 h-6 w-20 rounded-full bg-edge" />
          </div>
        ))}
      </div>

      <div className="panel h-72 animate-pulse p-6" aria-hidden="true">
        <div className="h-3 w-32 rounded-full bg-edge-strong" />
        <div className="mt-6 h-48 rounded-card bg-edge/60" />
      </div>
    </div>
  );
}
