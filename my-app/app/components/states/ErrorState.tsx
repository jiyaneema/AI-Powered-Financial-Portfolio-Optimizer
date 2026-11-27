import { HiArrowPath, HiOutlineExclamationTriangle } from 'react-icons/hi2';
import { humanizeCode } from '@/lib/format';

interface ErrorStateProps {
  readonly code: string;
  readonly message: string;
  readonly requestId: string | null;
  readonly onRetry: () => void;
}

const HINTS: Record<string, string> = {
  NETWORK_UNREACHABLE:
    'Start the backend with `uvicorn app.main:app --reload` from the `backend/` directory, then run this again.',
  REQUEST_TIMEOUT:
    'The optimizer caps its own market-data fetch at four seconds, so a 30-second wait usually means the process is not responding. Check the backend logs.',
  MALFORMED_RESPONSE:
    'Confirm NEXT_PUBLIC_API_URL points at the FastAPI backend and not at another service.',
  VALIDATION_FAILED: 'Adjust the inputs on the left and submit again.',
};

/** Error state. Names the failure, shows the correlation id, offers one retry. */
export default function ErrorState({ code, message, requestId, onRetry }: ErrorStateProps) {
  const hint = HINTS[code];

  return (
    <div
      role="alert"
      className="panel flex flex-col gap-4 border-critical/35 bg-critical/8 p-6 sm:p-8"
    >
      <div className="flex items-start gap-4">
        <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-tile border border-critical/40 bg-critical/12 text-critical">
          <HiOutlineExclamationTriangle className="h-6 w-6" aria-hidden="true" />
        </span>
        <div className="min-w-0">
          <h2 className="text-lg font-semibold text-ink">The optimizer did not return a result</h2>
          <p className="mt-2 text-sm leading-7 text-ink-muted">{message}</p>
          {hint !== undefined && (
            <p className="mt-2 text-sm leading-7 text-ink-faint">{hint}</p>
          )}
        </div>
      </div>

      <dl className="grid gap-3 sm:grid-cols-2">
        <div className="tile p-3.5">
          <dt className="text-[0.7rem] uppercase tracking-[0.14em] text-ink-faint">Failure code</dt>
          <dd className="mt-1 font-mono text-sm text-ink">{humanizeCode(code)}</dd>
        </div>
        <div className="tile p-3.5">
          <dt className="text-[0.7rem] uppercase tracking-[0.14em] text-ink-faint">Request id</dt>
          <dd className="mt-1 truncate font-mono text-sm text-ink">{requestId ?? 'not issued'}</dd>
        </div>
      </dl>

      <button
        type="button"
        onClick={onRetry}
        className="inline-flex w-full items-center justify-center gap-2 rounded-full border border-edge-strong px-5 py-2.5 text-sm font-semibold text-ink transition-colors hover:bg-surface-raised sm:w-auto sm:self-start"
      >
        <HiArrowPath className="h-4 w-4" aria-hidden="true" />
        Try the same inputs again
      </button>
    </div>
  );
}
