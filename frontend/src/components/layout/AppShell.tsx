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
    <div className="min-h-screen min-h-dvh w-full max-w-full overflow-x-clip bg-bg text-ink flex flex-col">
      <TopNav />
      <main
        className={cn(
          'flex-1 w-full min-w-0',
          !fullWidth && 'mx-auto w-full max-w-shell 2xl:max-w-shell-wide px-4 sm:px-6 lg:px-8 py-5 sm:py-6 lg:py-8',
          !hideBottomBar && 'pb-[var(--bottom-bar-offset)] md:pb-8',
          className,
        )}
      >
        {children}
      </main>
      {!hideBottomBar && <MobileBottomBar />}
    </div>
  );
}
