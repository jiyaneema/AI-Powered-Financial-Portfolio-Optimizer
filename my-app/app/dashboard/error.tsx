'use client';

import Link from 'next/link';
import { HiArrowPath, HiOutlineExclamationTriangle } from 'react-icons/hi2';

interface DashboardErrorProps {
  readonly error: Error & { digest?: string };
  readonly reset: () => void;
}

/** Route-level error boundary for `/dashboard`. */
export default function DashboardError({ error, reset }: DashboardErrorProps) {
  return (
    <main className="flex min-h-[70vh] items-center justify-center px-5 py-16">
      <div
        role="alert"
        className="panel flex w-full max-w-xl flex-col gap-5 border-critical/35 p-6 sm:p-8"
      >
        <span className="flex h-12 w-12 items-center justify-center rounded-tile border border-critical/40 bg-critical/12 text-critical">
          <HiOutlineExclamationTriangle className="h-6 w-6" aria-hidden="true" />
        </span>

        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-ink">
            The studio stopped rendering
          </h1>
          <p className="mt-3 text-sm leading-7 text-ink-muted">
            Something in the dashboard threw before it could finish. Your inputs were not saved, so
            re-running is safe.
          </p>
          {error.digest !== undefined && (
            <p className="mt-3 font-mono text-xs text-ink-faint">digest {error.digest}</p>
          )}
        </div>

        <div className="flex flex-col gap-3 sm:flex-row">
          <button
            type="button"
            onClick={reset}
            className="brand-gradient inline-flex items-center justify-center gap-2 rounded-full px-5 py-2.5 text-sm font-semibold text-canvas-deep transition-transform hover:-translate-y-0.5"
          >
            <HiArrowPath className="h-4 w-4" aria-hidden="true" />
            Reload the studio
          </button>
          <Link
            href="/"
            className="inline-flex items-center justify-center rounded-full border border-edge-strong px-5 py-2.5 text-sm font-semibold text-ink transition-colors hover:bg-surface-raised"
          >
            Back to overview
          </Link>
        </div>
      </div>
    </main>
  );
}
