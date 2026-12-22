import type { ReactNode } from 'react';
import { cn } from '@/lib/cn';

export interface TabItem<T extends string> {
  value: T;
  label: string;
  count?: number;
  icon?: ReactNode;
  disabled?: boolean;
}

export interface TabsProps<T extends string> {
  items: ReadonlyArray<TabItem<T>>;
  value: T;
  onValueChange: (value: T) => void;
  variant?: 'underline' | 'pill';
  ariaLabel?: string;
  className?: string;
}

export function Tabs<T extends string>({
  items,
  value,
  onValueChange,
  variant = 'underline',
  ariaLabel = 'Tabs',
  className,
}: TabsProps<T>) {
  return (
    <div
      role="tablist"
      aria-label={ariaLabel}
      className={cn(
        'flex max-w-full min-w-0 items-center gap-1 overflow-x-auto overscroll-x-contain',
        variant === 'underline' ? 'w-full border-b border-border' : 'rounded-sm bg-surface-2 p-1 border border-border',
        className,
      )}
    >
      {items.map((item) => {
        const active = item.value === value;
        return (
          <button
            key={item.value}
            type="button"
            role="tab"
            aria-selected={active}
            disabled={item.disabled}
            onClick={() => onValueChange(item.value)}
            className={cn(
              'shrink-0 inline-flex items-center gap-1.5 whitespace-nowrap text-[14px] font-medium transition-colors duration-fast ease-paper',
              'disabled:opacity-45 disabled:cursor-not-allowed',
              variant === 'underline'
                ? cn(
                    'relative px-3 py-2.5 -mb-px border-b-2',
                    active
                      ? 'border-accent text-ink'
                      : 'border-transparent text-ink-muted hover:text-ink',
                  )
                : cn(
                    'px-3 py-1.5 rounded-sm',
                    active
                      ? 'bg-surface text-ink border border-border'
                      : 'border border-transparent text-ink-muted hover:text-ink',
                  ),
            )}
          >
            {item.icon && <span className="shrink-0">{item.icon}</span>}
            <span>{item.label}</span>
            {typeof item.count === 'number' && (
              <span
                className={cn(
                  'font-mono text-[11px] tabular-nums px-1.5 py-0.2 rounded-full',
                  active ? 'bg-surface-2 text-ink' : 'text-ink-muted',
                )}
              >
                {item.count}
              </span>
            )}
          </button>
        );
      })}
    </div>
  );
}
