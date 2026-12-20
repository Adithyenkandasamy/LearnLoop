import { Link } from 'react-router-dom';
import { BrandLogo, Button, ThemeToggle } from '@/components/ui';
import { BoundaryExplainer } from '@/features/landing/BoundaryExplainer';
import { FeaturesList } from '@/features/landing/FeaturesList';
import { HeroSection } from '@/features/landing/HeroSection';
import { HowItWorks } from '@/features/landing/HowItWorks';
import { LandingFooter } from '@/features/landing/LandingFooter';
import { PreviewStrip } from '@/features/landing/PreviewStrip';

export function LandingPage() {
  return (
    <div className="min-h-screen bg-bg text-ink flex flex-col">
      <header className="sticky top-0 z-30 border-b border-border bg-bg/95">
        <div className="mx-auto max-w-[1200px] px-5 h-16 flex items-center justify-between gap-4">
          <div className="flex items-center gap-8">
            <Link to="/" className="inline-flex items-center shrink-0">
              <BrandLogo />
            </Link>
            <nav aria-label="Primary" className="hidden md:flex items-center gap-6">
              <a
                href="#preview"
                className="text-[14px] text-ink-muted hover:text-ink transition-colors duration-fast"
              >
                Product
              </a>
              <a
                href="#features"
                className="text-[14px] text-ink-muted hover:text-ink transition-colors duration-fast"
              >
                Features
              </a>
              <a
                href="#how-it-works"
                className="text-[14px] text-ink-muted hover:text-ink transition-colors duration-fast"
              >
                How it works
              </a>
            </nav>
          </div>

          <div className="flex items-center gap-2.5">
            <ThemeToggle compact />
            <Link to="/login">
              <Button variant="ghost" size="sm">
                Log in
              </Button>
            </Link>
            <Link to="/signup">
              <Button variant="primary" size="sm">
                Start learning
              </Button>
            </Link>
          </div>
        </div>
      </header>

      <main className="flex-1">
        <HeroSection />
        <PreviewStrip />
        <FeaturesList />
        <HowItWorks />
        <BoundaryExplainer />
      </main>

      <LandingFooter />
    </div>
  );
}

export default LandingPage;
