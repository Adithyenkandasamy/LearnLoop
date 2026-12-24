import type { ReactNode } from 'react';
import { Check, Info } from 'lucide-react';
import { cn } from '@/lib/cn';
import { formatDuration } from '@/lib/time';

export interface DayCardProps {
  dayNumber: number;
  title: string;
  totalDurationSeconds: number;
  targetDurationSeconds?: number;
  itemCount?: number;
  overflowNote?: string | null;
  scheduledDateLabel?: string | null;
  isCompleted?: boolean;
  isToday?: boolean;
  onClick?: () => void;
  footer?: ReactNode;
  children?: ReactNode;
  className?: string;
}

/**
 * Index-card styled study day card with a tabular "DAY 03" label,
 * total duration, and honest overflow explanation whenever a day finishes
 * past the user's target to respect a topic boundary.
 */
export function DayCard({
  dayNumber,
  title,
  totalDurationSeconds,
  targetDurationSeconds,
  itemCount,
  overflowNote,
  scheduledDateLabel,
  isCompleted = false,
  isToday = false,
  onClick,
  footer,
  children,
  className,
}: DayCardProps) {
  const paddedDay = String(dayNumber).padStart(2, '0');
  const overflowSeconds =
    typeof targetDurationSeconds === 'number' && totalDurationSeconds > targetDurationSeconds
      ? totalDurationSeconds - targetDurationSeconds
      : 0;
  const computedOverflowNote =
    overflowNote ??
    (overflowSeconds >= 60
      ? `Runs ${formatDuration(overflowSeconds)} over target to finish the topic cleanly.`
      : null);

  const Tag = onClick ? 'button' : 'article';

  return (
    <Tag
      type={onClick ? 'button' : undefined}
      onClick={onClick}
      className={cn(
        'w-full min-w-0 max-w-full text-left rounded-card kl-surface-card border p-4 sm:p-5 flex flex-col gap-3',
        isToday && 'kl-today-card bg-surface-1',
        isCompleted && !isToday && 'border-success/35',
        onClick &&
          'kl-surface-card-interactive cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-bg',
        className,
      )}
    >
      <div className="flex flex-wrap items-start justify-between gap-x-3 gap-y-1.5">
        <div className="flex items-center gap-2 flex-wrap min-w-0">
          <span
            className={cn(
              'text-[11px] font-semibold tracking-[0.06em] uppercase tabular-nums',
              isToday ? 'text-accent-text' : isCompleted ? 'text-success' : 'text-text-subtle',
            )}
          >
            DAY {paddedDay}
          </span>
          {isToday && (
            <span className="rounded-full bg-accent-soft border border-accent/25 px-2.5 py-0.5 text-[11px] font-semibold text-accent-text leading-4">
              Today
            </span>
          )}
          {scheduledDateLabel && (
            <span className="font-mono text-[11px] text-text-subtle tabular-nums">
              {scheduledDateLabel}
            </span>
          )}
        </div>

        <div className="flex items-center gap-2 shrink-0">
          {isCompleted && (
            <span
              className="inline-flex h-5 w-5 items-center justify-center rounded-full bg-success-soft text-success"
              aria-label="Completed"
            >
              <Check className="h-3 w-3" strokeWidth={2.25} />
            </span>
          )}
          <span className="font-mono text-[12px] font-semibold text-text tabular-nums">
            {formatDuration(totalDurationSeconds)}
          </span>
        </div>
      </div>

      <div className="min-w-0">
        <h3 className="font-sans text-[15px] font-semibold leading-snug text-text break-words">
          {title}
        </h3>
        {typeof itemCount === 'number' && (
          <p className="mt-0.5 text-[12px] text-text-muted tabular-nums">
            {itemCount} {itemCount === 1 ? 'lesson' : 'lessons'}
          </p>
        )}
      </div>

      {children}

      {computedOverflowNote && (
        <p className="flex items-start gap-2 rounded-sm bg-warning-soft/85 px-2.5 py-2 text-[12px] leading-snug text-[var(--warning-text)]">
          <Info className="h-3.5 w-3.5 shrink-0 mt-0.5 text-[var(--warning-text)]" strokeWidth={1.85} aria-hidden="true" />
          <span>{computedOverflowNote}</span>
        </p>
      )}

      {footer && <div className="pt-2.5 border-t border-border">{footer}</div>}
    </Tag>
  );
}
