import type { ReactNode } from 'react';
import { cn } from '@/lib/cn';
import { MobileBottomBar } from './MobileBottomBar';
import { TopNav } from './TopNav';

export interface AppShellProps {
  children: ReactNode;
  fullWidth?: boolean;
  hideBottomBar?: boolean;
  className?: string;
}

export function AppShell({
  children,
  fullWidth = false,
  hideBottomBar = false,
  className,
}: AppShellProps) {
  return (
    <div className="min-h-screen bg-bg text-ink flex flex-col">
      <TopNav />
      <main
        className={cn(
          'flex-1 w-full',
          !fullWidth && 'mx-auto max-w-7xl px-4 sm:px-6 py-6 sm:py-8',
          !hideBottomBar && 'pb-20 md:pb-8',
          className,
        )}
      >
        {children}
      </main>
      {!hideBottomBar && <MobileBottomBar />}
    </div>
  );
}
