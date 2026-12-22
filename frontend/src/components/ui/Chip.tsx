import type { ButtonHTMLAttributes, HTMLAttributes, ReactNode } from 'react';
import { cn } from '@/lib/cn';

export type ChipTone = 'neutral' | 'accent' | 'done' | 'highlight' | 'danger';

export interface ChipProps extends HTMLAttributes<HTMLSpanElement> {
  tone?: ChipTone;
  mono?: boolean;
  icon?: ReactNode;
}

const TONE_CLASSES: Record<ChipTone, string> = {
  neutral: 'bg-surface-2 border-border text-ink-muted',
  accent: 'bg-accent/10 border-accent/40 text-accent-text',
  done: 'bg-[var(--done-wash)] border-done/40 text-done',
  highlight: 'bg-[var(--highlight-wash)] border-border text-ink',
  danger: 'bg-[var(--danger-wash)] border-danger/40 text-danger',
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
        mono && 'font-mono tabular-nums',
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
        'inline-flex max-w-full items-center justify-center rounded-full border px-3 py-1 text-center text-[13px] font-medium transition-colors duration-fast ease-paper',
        mono && 'font-mono tabular-nums',
        selected
          ? 'bg-ink border-ink text-surface'
          : 'bg-surface border-border text-ink hover:bg-surface-2',
        'disabled:opacity-50 disabled:cursor-not-allowed',
        className,
      )}
      {...props}
    >
      {children}
    </button>
  );
}
