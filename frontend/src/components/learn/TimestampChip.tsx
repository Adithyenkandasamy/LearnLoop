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
 * Mono 12px timestamp jump chip with crisp 1px border.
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
        'inline-flex shrink-0 items-center whitespace-nowrap rounded-sm border px-1.5 py-0.5 font-mono text-[12px] leading-4 tabular-nums',
        'transition-colors duration-fast ease-paper',
        active
          ? 'bg-accent/15 border-accent text-accent-text'
          : 'bg-surface border-border text-ink hover:border-ink hover:bg-surface-2',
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
