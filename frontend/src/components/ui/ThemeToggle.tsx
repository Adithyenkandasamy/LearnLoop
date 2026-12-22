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

  if (compact) {
    const nextIndex = (CYCLE_ORDER.indexOf(theme) + 1) % CYCLE_ORDER.length;
    const nextTheme = CYCLE_ORDER[nextIndex] ?? 'light';
    const Icon = theme === 'dark' ? Moon : theme === 'light' ? Sun : Monitor;

    return (
      <button
        type="button"
        onClick={() => setTheme(nextTheme)}
        aria-label={`Theme: ${LABELS[theme]}. Switch to ${LABELS[nextTheme]}.`}
        title={`Theme: ${LABELS[theme]}`}
        className={cn(
          'inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-sm border border-border bg-surface text-ink-muted',
          'hover:bg-surface-2 hover:text-ink transition-colors duration-fast ease-paper',
          className,
        )}
      >
        <Icon className="h-4 w-4" strokeWidth={1.5} />
      </button>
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
              'inline-flex items-center gap-1.5 rounded-sm px-2.5 py-1 text-[13px] font-medium transition-colors duration-fast ease-paper',
              active
                ? 'bg-surface text-ink border border-border'
                : 'border border-transparent text-ink-muted hover:text-ink',
            )}
          >
            <Icon className="h-3.5 w-3.5" strokeWidth={1.5} />
            <span>{LABELS[mode]}</span>
          </button>
        );
      })}
    </div>
  );
}
