import type { Metadata } from 'next';
import Link from 'next/link';
import { HiChevronLeft } from 'react-icons/hi2';
import DashboardClient from '../components/DashboardClient';

export const metadata: Metadata = {
  title: 'Portfolio studio — Nebula Invest',
  description:
    'Run the mean-variance optimizer and read the allocation, efficient frontier, simulated outcomes, backtest, correlations and risk decomposition it produced.',
};

export default function DashboardPage() {
  return (
    <main className="relative overflow-hidden px-4 py-6 sm:px-6 lg:px-10 lg:py-10">
      <div className="hero-blob left-6 top-16 h-72 w-72 bg-brand-500/14" aria-hidden="true" />
      <div className="hero-blob right-10 top-4 h-96 w-96 bg-accent-500/12" aria-hidden="true" />

      <div className="relative z-10 mx-auto flex max-w-[110rem] flex-col gap-6">
        <header className="flex flex-col gap-4">
          <nav aria-label="Breadcrumb">
            <Link
              href="/"
              className="inline-flex items-center gap-1.5 rounded-full border border-edge px-3.5 py-1.5 text-xs font-semibold text-ink-muted transition-colors hover:bg-surface-raised hover:text-ink"
            >
              <HiChevronLeft className="h-4 w-4" aria-hidden="true" />
              Back to overview
            </Link>
          </nav>

          <div className="max-w-3xl">
            <p className="eyebrow">Portfolio studio</p>
            <h1 className="mt-3 text-balance text-3xl font-semibold tracking-tight text-ink sm:text-4xl">
              Solve a mandate, then read the evidence
            </h1>
            <p className="mt-3 text-sm leading-7 text-ink-muted sm:text-base">
              Every panel on this page is rendered from one optimizer response. Nothing is cached
              from a previous run, nothing is interpolated, and nothing is shown until the solver
              has returned.
            </p>
          </div>
        </header>

        <DashboardClient />
      </div>
    </main>
  );
}
