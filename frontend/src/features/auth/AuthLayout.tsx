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
    <div className="min-h-screen bg-bg text-ink flex flex-col">
      <header className="h-14 border-b border-border bg-bg">
        <div className="mx-auto flex h-full max-w-5xl items-center justify-between px-4 sm:px-6">
          <Link to="/" className="focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent rounded-sm">
            <BrandLogo markSize={22} />
          </Link>
          <ThemeToggle />
        </div>
      </header>

      <main className="flex-1 flex items-center justify-center px-4 py-10">
        <div className="w-full max-w-md space-y-5">
          <div className="space-y-1.5">
            <h1 className="font-serif text-[32px] font-medium leading-tight tracking-[-0.02em] text-ink">
              {title}
            </h1>
            <p className="text-[15px] text-ink-muted">{subtitle}</p>
          </div>

          <Card variant="index" className="p-6">
            {children}
          </Card>

          {footer && <div className="text-center text-[14px] text-ink-muted">{footer}</div>}
        </div>
      </main>
    </div>
  );
}
