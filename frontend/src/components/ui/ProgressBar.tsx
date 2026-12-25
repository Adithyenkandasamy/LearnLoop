import { cn } from '@/lib/cn';
import { clampProgress } from '@/lib/uiHelpers';

export type ProgressBarVariant = 'accent' | 'success' | 'neutral';
export type ProgressBarSize = 'sm' | 'md';

export interface ProgressBarProps {
  /** Progress percentage; safely clamped between 0 and 100. */
  value: number;
  label?: string;
  showValue?: boolean;
  variant?: ProgressBarVariant;
  size?: ProgressBarSize;
  className?: string;
}

const SIZE_CLASSES: Record<ProgressBarSize, string> = {
  sm: 'h-1.5',
  md: 'h-2',
};

const FILL_CLASSES: Record<ProgressBarVariant, string> = {
  accent: 'bg-accent',
  success: 'bg-success',
  neutral: 'bg-text-secondary',
};

export function ProgressBar({
  value,
  label,
  showValue = false,
  variant,
  size = 'sm',
  className,
}: ProgressBarProps) {
  const clamped = clampProgress(value);
  const rounded = Math.round(clamped);
  const resolvedVariant: ProgressBarVariant =
    variant ?? (clamped >= 100 ? 'success' : 'accent');

  return (
    <div className={cn('w-full min-w-0 space-y-1.5', className)}>
      {(label || showValue) && (
        <div className="flex items-center justify-between gap-2 text-[12px] leading-4">
          {label ? (
            <span className="min-w-0 truncate text-text-secondary">{label}</span>
          ) : (
            <span />
          )}
          {showValue && (
            <span className="shrink-0 font-medium tabular-nums text-text-muted">
              {rounded}%
            </span>
          )}
        </div>
      )}
      <div
        role="progressbar"
        aria-label={label ?? 'Progress'}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={rounded}
        className={cn(
          'w-full overflow-hidden rounded-full bg-track',
          SIZE_CLASSES[size],
        )}
      >
        <div
          className={cn(
            'h-full rounded-full transition-[width] duration-base ease-paper',
            FILL_CLASSES[resolvedVariant],
          )}
          style={{ width: `${clamped}%` }}
        />
      </div>
    </div>
  );
}
