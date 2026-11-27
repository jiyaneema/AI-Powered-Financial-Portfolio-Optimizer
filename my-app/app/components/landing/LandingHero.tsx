'use client';

import Link from 'next/link';
import { motion, useReducedMotion } from 'framer-motion';
import { HiArrowRight, HiSparkles } from 'react-icons/hi2';

interface Fact {
  readonly label: string;
  readonly value: string;
}

/**
 * Facts about the *system*, not about any portfolio: each one is a fixed design
 * decision from the spec, so nothing here pretends to be a result.
 */
const FACTS: readonly Fact[] = [
  { label: 'Asset universe', value: 'Nine ETFs, fixed' },
  { label: 'Estimation window', value: 'Five years of daily returns' },
  { label: 'Frontier resolution', value: 'Forty solved portfolios' },
  { label: 'Data tiers', value: 'Live → cache → snapshot → synthetic' },
];

export default function LandingHero() {
  const prefersReducedMotion = useReducedMotion();
  const animate = prefersReducedMotion !== true;

  return (
    <header className="flex flex-col gap-10 lg:flex-row lg:items-center lg:justify-between">
      <motion.div
        className="max-w-2xl"
        initial={animate ? { opacity: 0, y: 24 } : false}
        animate={animate ? { opacity: 1, y: 0 } : undefined}
        transition={{ duration: 0.6, ease: [0.22, 1, 0.36, 1] }}
      >
        <span className="inline-flex items-center gap-2 rounded-full border border-brand-400/30 bg-brand-400/10 px-4 py-1.5 text-xs font-semibold uppercase tracking-[0.18em] text-brand-200">
          <HiSparkles className="h-4 w-4" aria-hidden="true" />
          Nebula Invest
        </span>

        <h1 className="mt-6 text-balance text-4xl font-semibold leading-[1.05] tracking-tight text-ink sm:text-5xl lg:text-6xl">
          Portfolio optimization that{' '}
          <span className="brand-gradient-text">shows its working</span>.
        </h1>

        <p className="mt-6 max-w-xl text-base leading-8 text-ink-muted sm:text-lg">
          Mean-variance optimization with Ledoit–Wolf shrinkage and Black–Litterman expected
          returns, rendered without a single decorative number. If a figure is on screen, the
          optimizer produced it — and if the data was degraded, the page says so before it says
          anything else.
        </p>

        <div className="mt-8 flex flex-col gap-3 sm:flex-row sm:items-center">
          <Link
            href="/dashboard"
            className="brand-gradient inline-flex items-center justify-center gap-2 rounded-full px-6 py-3.5 text-base font-bold text-canvas-deep shadow-float transition-transform hover:-translate-y-0.5"
          >
            Launch the studio
            <HiArrowRight className="h-5 w-5" aria-hidden="true" />
          </Link>
          <Link
            href="#method"
            className="inline-flex items-center justify-center gap-2 rounded-full border border-edge-strong px-6 py-3.5 text-base font-semibold text-ink transition-colors hover:bg-surface-raised"
          >
            How it works
          </Link>
        </div>
      </motion.div>

      <motion.dl
        className="panel grid w-full grid-cols-1 gap-3 p-5 sm:grid-cols-2 sm:p-6 lg:max-w-md"
        initial={animate ? { opacity: 0, y: 32 } : false}
        animate={animate ? { opacity: 1, y: 0 } : undefined}
        transition={{ duration: 0.6, delay: 0.12, ease: [0.22, 1, 0.36, 1] }}
      >
        {FACTS.map((fact) => (
          <div key={fact.label} className="tile p-4">
            <dt className="text-[0.7rem] font-medium uppercase tracking-[0.14em] text-ink-faint">
              {fact.label}
            </dt>
            <dd className="mt-2 text-sm font-semibold leading-6 text-ink">{fact.value}</dd>
          </div>
        ))}
      </motion.dl>
    </header>
  );
}
