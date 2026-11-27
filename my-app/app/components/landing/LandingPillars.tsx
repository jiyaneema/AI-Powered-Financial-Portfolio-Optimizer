import { HiOutlineEye, HiOutlinePresentationChartLine, HiOutlineShieldCheck } from 'react-icons/hi2';
import type { IconType } from 'react-icons';

interface Pillar {
  readonly icon: IconType;
  readonly title: string;
  readonly copy: string;
}

const PILLARS: readonly Pillar[] = [
  {
    icon: HiOutlineEye,
    title: 'Nothing decorative',
    copy: 'No sample metrics, no placeholder allocation, no confidence score invented to fill a tile. Before the first run the dashboard is honestly empty.',
  },
  {
    icon: HiOutlinePresentationChartLine,
    title: 'Six views of one answer',
    copy: 'Allocation, efficient frontier, simulated outcome range, realized backtest against 60/40, correlation matrix and risk decomposition — all from a single response.',
  },
  {
    icon: HiOutlineShieldCheck,
    title: 'Degradation in the open',
    copy: 'Cache, snapshot and synthetic tiers each carry a banner and a disclaimer. An HTTP 200 only promises internal consistency, and the UI says exactly that.',
  },
];

/** Three product pillars. Copy only — no numbers, so nothing can go stale. */
export default function LandingPillars() {
  return (
    <section aria-labelledby="pillars-heading" className="flex flex-col gap-6">
      <div className="max-w-2xl">
        <p className="eyebrow">Why it looks like this</p>
        <h2
          id="pillars-heading"
          className="mt-3 text-balance text-2xl font-semibold tracking-tight text-ink sm:text-3xl"
        >
          Built so every number can be traced back to the optimizer
        </h2>
      </div>

      <ul className="grid gap-4 md:grid-cols-3">
        {PILLARS.map((pillar) => (
          <li key={pillar.title} className="panel flex flex-col gap-3 p-5 sm:p-6">
            <span className="brand-gradient-soft flex h-11 w-11 items-center justify-center rounded-tile border border-edge text-brand-300">
              <pillar.icon className="h-5 w-5" aria-hidden="true" />
            </span>
            <h3 className="text-lg font-semibold tracking-tight text-ink">{pillar.title}</h3>
            <p className="text-sm leading-7 text-ink-muted">{pillar.copy}</p>
          </li>
        ))}
      </ul>
    </section>
  );
}
