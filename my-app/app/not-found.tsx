import Link from 'next/link';
import { HiArrowRight } from 'react-icons/hi2';

/** 404 route. */
export default function NotFound() {
  return (
    <main className="flex min-h-[70vh] items-center justify-center px-5 py-16">
      <div className="panel flex w-full max-w-xl flex-col gap-5 p-6 sm:p-8">
        <p className="eyebrow">404</p>
        <h1 className="text-2xl font-semibold tracking-tight text-ink sm:text-3xl">
          There is nothing at this address
        </h1>
        <p className="text-sm leading-7 text-ink-muted">
          This app has two pages: the overview and the portfolio studio. Pick one.
        </p>

        <div className="flex flex-col gap-3 sm:flex-row">
          <Link
            href="/"
            className="inline-flex items-center justify-center rounded-full border border-edge-strong px-5 py-2.5 text-sm font-semibold text-ink transition-colors hover:bg-surface-raised"
          >
            Overview
          </Link>
          <Link
            href="/dashboard"
            className="brand-gradient inline-flex items-center justify-center gap-2 rounded-full px-5 py-2.5 text-sm font-semibold text-canvas-deep transition-transform hover:-translate-y-0.5"
          >
            Portfolio studio
            <HiArrowRight className="h-4 w-4" aria-hidden="true" />
          </Link>
        </div>
      </div>
    </main>
  );
}
