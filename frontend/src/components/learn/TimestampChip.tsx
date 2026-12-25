import type { ButtonHTMLAttributes } from 'react';
import { cn } from '@/lib/cn';
import { formatTimestamp } from '@/lib/time';

export interface TimestampChipProps
  extends Omit<ButtonHTMLAttributes<HTMLButtonElement>, 'onClick'> {
  seconds: number;
  label?: string;
  onSeek?: (seconds: number) => void;
  active?: boolean;
}

/**
 * Tabular 12px timestamp jump chip on surface-2.
 * Clicking invokes onSeek(seconds) to jump the embedded player.
 */
export function TimestampChip({
  seconds,
  label,
  onSeek,
  active = false,
  className,
  type = 'button',
  ...props
}: TimestampChipProps) {
  const formatted = label ?? formatTimestamp(seconds);
  const interactive = typeof onSeek === 'function' && !props.disabled;

  return (
    <button
      type={type}
      disabled={!interactive && props.disabled}
      onClick={() => onSeek?.(seconds)}
      aria-label={`Jump to ${formatted}`}
      className={cn(
        'inline-flex shrink-0 items-center whitespace-nowrap rounded-sm border px-2 py-0.5 text-[12px] font-medium leading-4 tabular-nums',
        'transition-colors duration-fast ease-paper',
        active
          ? 'bg-accent-soft border-accent/45 text-accent-text'
          : 'bg-surface-2 border-border text-text-secondary hover:border-border-strong hover:text-text hover:bg-surface-hover',
        !interactive && 'cursor-default',
        'disabled:opacity-50 disabled:cursor-not-allowed',
        className,
      )}
      {...props}
    >
      {formatted}
    </button>
  );
}
