import type { ButtonHTMLAttributes, HTMLAttributes, ReactNode } from 'react';
import { cn } from '@/lib/cn';

export type ChipTone = 'neutral' | 'accent' | 'done' | 'success' | 'warning' | 'highlight' | 'danger';

export interface ChipProps extends HTMLAttributes<HTMLSpanElement> {
  tone?: ChipTone;
  mono?: boolean;
  icon?: ReactNode;
}

const TONE_CLASSES: Record<ChipTone, string> = {
  neutral: 'bg-surface-2 border-border text-text-secondary',
  accent: 'bg-accent-soft border-accent/35 text-accent-text',
  done: 'bg-success-soft border-success/35 text-success',
  success: 'bg-success-soft border-success/35 text-success',
  warning: 'bg-warning-soft border-warning/35 text-[var(--warning-text)]',
  highlight: 'bg-warning-soft border-warning/35 text-[var(--warning-text)]',
  danger: 'bg-danger-soft border-danger/35 text-danger',
};

export function Chip({
  tone = 'neutral',
  mono = false,
  icon,
  className,
  children,
  ...props
}: ChipProps) {
  return (
    <span
      className={cn(
        'inline-flex max-w-full items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[12px] font-medium leading-5 whitespace-nowrap',
        mono && 'tabular-nums',
        TONE_CLASSES[tone],
        className,
      )}
      {...props}
    >
      {icon && <span className="shrink-0">{icon}</span>}
      {children}
    </span>
  );
}

export interface SelectableChipProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  selected?: boolean;
  mono?: boolean;
}

export function SelectableChip({
  selected = false,
  mono = false,
  className,
  children,
  type = 'button',
  ...props
}: SelectableChipProps) {
  return (
    <button
      type={type}
      aria-pressed={selected}
      className={cn(
        'inline-flex max-w-full items-center justify-center rounded-full border px-3 py-1.5 text-center text-[13px] font-medium transition-colors duration-fast ease-paper',
        mono && 'tabular-nums',
        selected
          ? 'bg-accent-soft border-accent/60 text-accent-text'
          : 'bg-surface-2 border-border text-text-secondary hover:bg-surface-hover hover:text-text',
        'disabled:opacity-50 disabled:cursor-not-allowed',
        className,
      )}
      {...props}
    >
      {children}
    </button>
  );
}
