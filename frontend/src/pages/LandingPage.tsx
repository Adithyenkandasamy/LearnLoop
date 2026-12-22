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
    <div className="min-h-[100dvh] bg-bg text-ink flex flex-col overflow-x-clip">
      <header className="sticky top-0 z-30 border-b border-border bg-bg/95">
        <div className="mx-auto w-full max-w-[1440px] 2xl:max-w-[1600px] px-3 sm:px-6 lg:px-8 xl:px-12 h-14 sm:h-16 flex items-center justify-between gap-2 sm:gap-4">
          <div className="flex items-center gap-4 lg:gap-8 min-w-0">
            <Link to="/" className="inline-flex items-center shrink-0">
              <BrandLogo
                markSize={20}
                className="sm:[&_img]:h-6 sm:[&_img]:w-6 [&_.font-serif]:text-[16px] sm:[&_.font-serif]:text-[20px] whitespace-nowrap"
              />
            </Link>
            <nav aria-label="Primary" className="hidden md:flex items-center gap-5 lg:gap-7 shrink-0">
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

          <div className="flex items-center gap-1.5 sm:gap-2.5 shrink-0">
            <ThemeToggle compact className="h-8 w-8 sm:h-9 sm:w-9" />
            <Link to="/login">
              <Button variant="ghost" size="sm" className="px-2 sm:px-3 text-[12px] sm:text-[13px]">
                Log in
              </Button>
            </Link>
            <Link to="/signup">
              <Button variant="primary" size="sm" className="px-2.5 sm:px-3 text-[12px] sm:text-[13px]">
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
