interface Step {
  readonly step: string;
  readonly title: string;
  readonly copy: string;
}

const STEPS: readonly Step[] = [
  {
    step: '01',
    title: 'Estimate, carefully',
    copy: 'Daily returns over a five-year window are turned into a covariance matrix, then shrunk toward a constant-correlation target. Shrinkage is what stops two near-collinear holdings from producing a knife-edge solution.',
  },
  {
    step: '02',
    title: 'Reverse-optimize the returns',
    copy: 'Expected returns are implied from a market-weight prior rather than read off five years of history, because the standard error of a five-year mean return is larger than the signal it carries.',
  },
  {
    step: '03',
    title: 'Solve the mandate',
    copy: 'Your risk tolerance selects the objective — minimum variance, maximum Sharpe, or maximum return inside a volatility budget — and your horizon tilts the equity bounds.',
  },
  {
    step: '04',
    title: 'Report the degradation',
    copy: 'Market data falls back through cache, then a committed historical snapshot, then synthetic. Each tier is named on screen, because a silently faked number is worse than a visible error.',
  },
];

/** The method section: the reasoning an interviewer would ask about, in order. */
export default function LandingMethod() {
  return (
    <section id="method" aria-labelledby="method-heading" className="flex flex-col gap-6">
      <div className="max-w-2xl">
        <p className="eyebrow">Method</p>
        <h2
          id="method-heading"
          className="mt-3 text-balance text-2xl font-semibold tracking-tight text-ink sm:text-3xl"
        >
          Four steps, each one defensible on its own
        </h2>
      </div>

      <ol className="grid gap-4 md:grid-cols-2">
        {STEPS.map((step) => (
          <li key={step.step} className="panel flex flex-col gap-3 p-5 sm:p-6">
            <span className="font-mono text-sm font-semibold text-brand-300">{step.step}</span>
            <h3 className="text-lg font-semibold tracking-tight text-ink">{step.title}</h3>
            <p className="text-sm leading-7 text-ink-muted">{step.copy}</p>
          </li>
        ))}
      </ol>
    </section>
  );
}
