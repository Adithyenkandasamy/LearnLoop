import type { ReactNode } from 'react';
import { Link } from 'react-router-dom';
import { BrandLogo, Card, ThemeToggle } from '@/components/ui';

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
  return (
    <div className="min-h-[100dvh] bg-bg text-ink flex flex-col overflow-x-clip">
      <header className="h-14 border-b border-border bg-bg shrink-0">
        <div className="mx-auto flex h-full w-full max-w-[1440px] 2xl:max-w-[1600px] items-center justify-between gap-2 px-3 sm:px-6 lg:px-8">
          <Link
            to="/"
            className="focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent rounded-sm shrink-0"
          >
            <BrandLogo
              markSize={20}
              className="sm:[&_img]:h-[22px] sm:[&_img]:w-[22px] [&_.font-serif]:text-[17px] sm:[&_.font-serif]:text-[20px] whitespace-nowrap"
            />
          </Link>
          <div className="shrink-0">
            <ThemeToggle compact className="sm:hidden h-8 w-8" />
            <ThemeToggle className="hidden sm:inline-flex" />
          </div>
        </div>
      </header>

      <main className="flex-1 flex items-center justify-center px-4 sm:px-6 py-[clamp(1.25rem,4vh,2.75rem)]">
        <div className="w-full max-w-[min(100%,28rem)] space-y-4 sm:space-y-5 min-w-0">
          <div className="space-y-1 sm:space-y-1.5">
            <h1 className="font-serif text-[clamp(1.65rem,1.4vw+1.15rem,2.15rem)] font-medium leading-tight tracking-[-0.02em] text-ink">
              {title}
            </h1>
            <p className="text-[clamp(0.875rem,0.2vw+0.82rem,0.95rem)] leading-[1.5] text-ink-muted">
              {subtitle}
            </p>
          </div>

          <Card variant="index" className="p-4 sm:p-6">
            {children}
          </Card>

          {footer && <div className="text-center text-[14px] text-ink-muted">{footer}</div>}
        </div>
      </main>
    </div>
  );
}
