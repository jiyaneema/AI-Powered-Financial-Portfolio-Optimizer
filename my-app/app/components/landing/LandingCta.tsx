import Link from 'next/link';
import { HiArrowRight } from 'react-icons/hi2';

/** Closing call to action. One destination, no competing links. */
export default function LandingCta() {
  return (
    <section
      aria-labelledby="cta-heading"
      className="panel flex flex-col gap-5 p-6 sm:flex-row sm:items-center sm:justify-between sm:p-8"
    >
      <div className="max-w-xl">
        <p className="eyebrow">Ready when you are</p>
        <h2
          id="cta-heading"
          className="mt-3 text-balance text-2xl font-semibold tracking-tight text-ink sm:text-3xl"
        >
          Four inputs, one solved portfolio, every assumption on screen
        </h2>
      </div>
      <Link
        href="/dashboard"
        className="brand-gradient inline-flex shrink-0 items-center justify-center gap-2 rounded-full px-6 py-3.5 text-base font-bold text-canvas-deep shadow-float transition-transform hover:-translate-y-0.5"
      >
        Start building
        <HiArrowRight className="h-5 w-5" aria-hidden="true" />
      </Link>
    </section>
  );
}
