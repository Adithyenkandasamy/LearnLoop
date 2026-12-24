import { useId } from 'react';
import { Monitor, Moon, Sun } from 'lucide-react';
import { cn } from '@/lib/cn';
import { useUiStore } from '@/stores/uiStore';
import type { ThemeMode } from '@/types';

export interface ThemeToggleProps {
  compact?: boolean;
  className?: string;
}

const CYCLE_ORDER: ThemeMode[] = ['light', 'dark', 'system'];

const LABELS: Record<ThemeMode, string> = {
  light: 'Light',
  dark: 'Dark',
  system: 'System',
};

export function ThemeToggle({ compact = false, className }: ThemeToggleProps) {
  const theme = useUiStore((s) => s.theme);
  const setTheme = useUiStore((s) => s.setTheme);
  const tooltipId = useId();

  if (compact) {
    const nextIndex = (CYCLE_ORDER.indexOf(theme) + 1) % CYCLE_ORDER.length;
    const nextTheme = CYCLE_ORDER[nextIndex] ?? 'light';
    const Icon = theme === 'dark' ? Moon : theme === 'light' ? Sun : Monitor;

    return (
      <div className="group relative inline-flex shrink-0">
        <button
          type="button"
          onClick={() => setTheme(nextTheme)}
          aria-label={`Theme: ${LABELS[theme]}. Switch to ${LABELS[nextTheme]}.`}
          aria-describedby={tooltipId}
          className={cn(
            'inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-sm border border-border bg-surface-1 text-text-secondary',
            'shadow-[var(--inner-highlight)]',
            'hover:bg-surface-hover hover:border-border-strong hover:text-text',
            'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-bg',
            'transition-[background-color,border-color,color] duration-base ease-paper',
            className,
          )}
        >
          <span
            key={theme}
            className="inline-flex items-center justify-center transition-transform duration-base ease-paper group-hover:rotate-[-18deg] group-hover:scale-110 motion-reduce:transform-none"
          >
            <Icon className="h-4 w-4" strokeWidth={1.65} />
          </span>
        </button>

        {/* Custom tooltip positioned strictly below the button so it never overlaps adjacent nav items */}
        <span
          id={tooltipId}
          role="tooltip"
          className={cn(
            'pointer-events-none absolute left-1/2 top-[calc(100%+8px)] z-50 -translate-x-1/2 -translate-y-1',
            'whitespace-nowrap rounded-sm border border-border-strong bg-surface-2 px-2.5 py-1 text-[11px] font-medium leading-none text-text shadow-popover',
            'opacity-0 transition-[opacity,transform] duration-fast ease-paper',
            'group-hover:translate-y-0 group-hover:opacity-100',
            'group-focus-within:translate-y-0 group-focus-within:opacity-100',
          )}
        >
          Theme: {LABELS[theme]}
        </span>
      </div>
    );
  }

  return (
    <div
      role="group"
      aria-label="Color theme"
      className={cn(
        'inline-flex flex-wrap max-w-full items-center rounded-sm border border-border bg-surface-2 p-0.5',
        className,
      )}
    >
      {CYCLE_ORDER.map((mode) => {
        const active = theme === mode;
        const Icon = mode === 'dark' ? Moon : mode === 'light' ? Sun : Monitor;
        return (
          <button
            key={mode}
            type="button"
            onClick={() => setTheme(mode)}
            aria-pressed={active}
            className={cn(
              'inline-flex items-center gap-1.5 rounded-sm px-2.5 py-1 text-[13px] font-medium transition-[background-color,color,border-color] duration-fast ease-paper',
              'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-1 focus-visible:ring-offset-surface-2',
              active
                ? 'bg-surface-1 text-text border border-border shadow-[var(--inner-highlight)]'
                : 'border border-transparent text-text-muted hover:text-text',
            )}
          >
            <Icon
              className={cn(
                'h-3.5 w-3.5 transition-transform duration-base ease-paper',
                active && 'scale-105',
              )}
              strokeWidth={1.65}
            />
            <span>{LABELS[mode]}</span>
          </button>
        );
      })}
    </div>
  );
}
