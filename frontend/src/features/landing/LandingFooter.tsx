import { Link } from 'react-router-dom';
import { ArrowRight } from 'lucide-react';
import { BrandLogo, Button } from '@/components/ui';

const FOOTER_LINKS = [
  { label: 'Product', to: '/#preview' },
  { label: 'Features', to: '/#features' },
  { label: 'About', to: '/about' },
  { label: 'Contact', to: '/contact' },
  { label: 'Privacy', to: '/privacy' },
  { label: 'Terms', to: '/terms' },
] as const;

export function LandingFooter() {
  return (
    <footer className="bg-bg">
      {/* Final CTA band */}
      <div className="border-b border-border py-16 lg:py-20">
        <div className="mx-auto max-w-[1200px] px-5 flex flex-col gap-6 sm:flex-row sm:items-end sm:justify-between">
          <div className="max-w-[54ch]">
            <p className="font-mono text-[11px] uppercase tracking-[0.08em] text-ink-muted mb-2.5">
              Ready when your next lecture is
            </p>
            <h2 className="font-serif text-[30px] sm:text-[38px] font-medium text-ink leading-[1.12]">
              Pick one video you have been putting off and turn it into a plan.
            </h2>
          </div>

          <div className="flex flex-wrap items-center gap-3 shrink-0">
            <Link to="/login">
              <Button variant="secondary" size="lg">
                Log in
              </Button>
            </Link>
            <Link to="/signup">
              <Button
                variant="primary"
                size="lg"
                rightIcon={<ArrowRight className="h-4 w-4" strokeWidth={1.75} />}
              >
                Start learning
              </Button>
            </Link>
          </div>
        </div>
      </div>

      {/* Footer links */}
      <div className="mx-auto max-w-[1200px] px-5 py-10 flex flex-col gap-6 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex flex-col gap-2">
          <Link to="/" className="w-fit focus-visible:outline-none">
            <BrandLogo />
          </Link>
          <p className="text-[13px] text-ink-muted">
            Structured study plans for long-form YouTube lectures.
          </p>
        </div>

        <nav aria-label="Footer navigation" className="flex flex-wrap items-center gap-x-6 gap-y-2">
          {FOOTER_LINKS.map((link) =>
            link.to.startsWith('/#') ? (
              <a
                key={link.label}
                href={link.to}
                className="text-[14px] text-ink-muted hover:text-ink transition-colors duration-fast"
              >
                {link.label}
              </a>
            ) : (
              <Link
                key={link.label}
                to={link.to}
                className="text-[14px] text-ink-muted hover:text-ink transition-colors duration-fast"
              >
                {link.label}
              </Link>
            ),
          )}
        </nav>
      </div>
    </footer>
  );
}
