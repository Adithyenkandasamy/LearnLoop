import type { ReactNode } from 'react';
import { Link } from 'react-router-dom';
import { BrandLogo, Card, ThemeToggle } from '@/components/ui';
import { useScrolled } from '@/hooks/useScrolled';
import { cn } from '@/lib/cn';

export function AuthLayout({
  title,
  subtitle,
  children,
  footer,
}: {
  title: string;
  subtitle: string;
  children: ReactNode;
  footer?: ReactNode;
}) {
  const scrolled = useScrolled(8);

  return (
    <div className="min-h-[100dvh] bg-bg text-text flex flex-col overflow-x-clip">
      <header
        className={cn(
          'sticky top-0 z-30 h-[72px] border-b shrink-0 transition-[background-color,border-color,backdrop-filter] duration-base ease-paper',
          scrolled ? 'kl-nav-scrolled' : 'border-border bg-bg',
        )}
      >
        <div className="mx-auto flex h-full w-full max-w-[1440px] px-4 sm:px-6 lg:px-8 items-center justify-between gap-3">
          <Link
            to="/"
            className="focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus rounded-sm shrink-0"
          >
            <BrandLogo markSize={24} className="whitespace-nowrap" />
          </Link>
          <div className="shrink-0">
            <ThemeToggle compact className="sm:hidden h-10 w-10" />
            <ThemeToggle className="hidden sm:inline-flex" />
          </div>
        </div>
      </header>

      <main className="flex-1 flex items-center justify-center px-4 sm:px-6 py-[clamp(1.5rem,5vh,3.5rem)]">
        <div className="w-full max-w-[min(100%,28rem)] space-y-5 min-w-0">
          <div className="space-y-1.5">
            <h1 className="font-serif text-[clamp(2rem,2.4vw,2.5rem)] font-medium leading-[1.1] tracking-[-0.02em] text-text">
              {title}
            </h1>
            <p className="text-[15px] leading-[1.6] text-text-secondary">
              {subtitle}
            </p>
          </div>

          <Card variant="surface" padding="lg">
            {children}
          </Card>

          {footer && <div className="text-center text-[14px] text-text-muted">{footer}</div>}
        </div>
      </main>
    </div>
  );
}
