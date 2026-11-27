'use client';

import Link from 'next/link';
import { HiArrowPath } from 'react-icons/hi2';

interface RootErrorProps {
  readonly error: Error & { digest?: string };
  readonly reset: () => void;
}

/** Root error boundary. Covers any route without its own boundary. */
export default function RootError({ error, reset }: RootErrorProps) {
  return (
    <main className="flex min-h-[70vh] items-center justify-center px-5 py-16">
      <div role="alert" className="panel flex w-full max-w-xl flex-col gap-5 p-6 sm:p-8">
        <p className="eyebrow">Unexpected error</p>
        <h1 className="text-2xl font-semibold tracking-tight text-ink sm:text-3xl">
          This page could not be rendered
        </h1>
        <p className="text-sm leading-7 text-ink-muted">
          The error has been logged to the browser console. Reloading is safe — nothing on this app
          writes to a server.
        </p>
        {error.digest !== undefined && (
          <p className="font-mono text-xs text-ink-faint">digest {error.digest}</p>
        )}

        <div className="flex flex-col gap-3 sm:flex-row">
          <button
            type="button"
            onClick={reset}
            className="brand-gradient inline-flex items-center justify-center gap-2 rounded-full px-5 py-2.5 text-sm font-semibold text-canvas-deep transition-transform hover:-translate-y-0.5"
          >
            <HiArrowPath className="h-4 w-4" aria-hidden="true" />
            Try again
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
