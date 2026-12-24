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
  /** Fit all tabs cleanly on one row without horizontal scrollbars. */
  fit?: boolean;
  ariaLabel?: string;
  className?: string;
}

export function Tabs<T extends string>({
  items,
  value,
  onValueChange,
  variant = 'underline',
  fit = false,
  ariaLabel = 'Tabs',
  className,
}: TabsProps<T>) {
  return (
    <div
      role="tablist"
      aria-label={ariaLabel}
      className={cn(
        'flex max-w-full min-w-0 items-center',
        fit ? 'w-full justify-between gap-0.5 overflow-hidden' : 'gap-1 overflow-x-auto scrollbar-none overscroll-x-contain',
        variant === 'underline'
          ? 'w-full border-b border-border'
          : 'rounded-sm bg-surface-2 p-1 border border-border',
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
              'inline-flex items-center justify-center whitespace-nowrap transition-colors duration-fast ease-paper',
              fit
                ? 'px-1.5 py-2.5 text-[12.5px] font-medium gap-1 shrink-0'
                : 'shrink-0 px-3 py-2.5 text-[14px] font-medium gap-1.5',
              'disabled:opacity-45 disabled:cursor-not-allowed',
              variant === 'underline'
                ? cn(
                    'relative -mb-px border-b-2',
                    active
                      ? 'border-accent text-text'
                      : 'border-transparent text-text-muted hover:text-text',
                  )
                : cn(
                    'rounded-sm py-1.5',
                    active
                      ? 'bg-surface-1 text-text border border-border'
                      : 'border border-transparent text-text-muted hover:text-text',
                  ),
            )}
          >
            {item.icon && <span className="shrink-0">{item.icon}</span>}
            <span>{item.label}</span>
            {typeof item.count === 'number' && (
              <span
                className={cn(
                  'text-[11px] tabular-nums px-1.5 py-0.5 rounded-full leading-none',
                  active ? 'bg-surface-2 text-text-secondary' : 'text-text-muted',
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
