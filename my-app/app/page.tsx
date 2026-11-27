import LandingCta from './components/landing/LandingCta';
import LandingHero from './components/landing/LandingHero';
import LandingMethod from './components/landing/LandingMethod';
import LandingPillars from './components/landing/LandingPillars';

/** Landing route. The dashboard lives at `/dashboard` as a real, linkable page. */
export default function HomePage() {
  return (
    <main className="relative overflow-hidden px-5 py-10 sm:px-8 lg:px-12 lg:py-16">
      <div className="hero-blob left-4 top-12 h-72 w-72 bg-brand-500/20" aria-hidden="true" />
      <div className="hero-blob right-8 top-24 h-96 w-96 bg-accent-500/18" aria-hidden="true" />
      <div className="hero-blob left-1/2 top-80 h-80 w-80 bg-brand-400/16" aria-hidden="true" />

      <div className="relative z-10 mx-auto flex max-w-7xl flex-col gap-16 lg:gap-24">
        <LandingHero />
        <LandingPillars />
        <LandingMethod />
        <LandingCta />
      </div>
    </main>
  );
}
