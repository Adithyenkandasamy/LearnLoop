import type { HTMLAttributes } from 'react';
import { cn } from '@/lib/cn';

export type CardVariant = 'surface' | 'subtle' | 'index' | 'outline';

export interface CardProps extends HTMLAttributes<HTMLDivElement> {
  variant?: CardVariant;
  padding?: 'none' | 'sm' | 'md' | 'lg';
}

const VARIANT_CLASSES: Record<CardVariant, string> = {
  surface: 'bg-surface border border-border',
  subtle: 'bg-surface-2 border border-border',
  index: 'bg-surface border border-border border-t-dashed',
  outline: 'bg-transparent border border-border',
};

const PADDING_CLASSES: Record<NonNullable<CardProps['padding']>, string> = {
  none: 'p-0',
  sm: 'p-3',
  md: 'p-4 sm:p-5',
  lg: 'p-4 sm:p-6',
};

export function Card({
  variant = 'surface',
  padding = 'md',
  className,
  ...props
}: CardProps) {
  return (
    <div
      className={cn(
        'min-w-0 max-w-full rounded-md text-ink',
        VARIANT_CLASSES[variant],
        variant === 'index' && 'index-card-top',
        PADDING_CLASSES[padding],
        className,
      )}
      {...props}
    />
  );
}
