import type { HTMLAttributes } from 'react';
import { cn } from '@/lib/cn';

export type CardVariant = 'surface' | 'subtle' | 'index' | 'outline';

export interface CardProps extends HTMLAttributes<HTMLDivElement> {
  variant?: CardVariant;
  padding?: 'none' | 'sm' | 'md' | 'lg';
  interactive?: boolean;
}

const VARIANT_CLASSES: Record<CardVariant, string> = {
  surface: 'kl-surface-card border',
  subtle: 'bg-surface-2 border border-border shadow-[var(--inner-highlight)]',
  index: 'kl-surface-card border',
  outline: 'bg-transparent border border-border',
};

const PADDING_CLASSES: Record<NonNullable<CardProps['padding']>, string> = {
  none: 'p-0',
  sm: 'p-3.5',
  md: 'p-5',
  lg: 'p-6',
};

export function Card({
  variant = 'surface',
  padding = 'md',
  interactive = false,
  className,
  ...props
}: CardProps) {
  return (
    <div
      className={cn(
        'min-w-0 max-w-full rounded-card text-text',
        VARIANT_CLASSES[variant],
        interactive && 'kl-surface-card-interactive',
        PADDING_CLASSES[padding],
        className,
      )}
      {...props}
    />
  );
}
