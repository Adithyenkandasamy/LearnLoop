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
 * Index-card styled study day card with a mono "DAY 03" label,
 * thin dashed top edge, total duration, and honest overflow explanation
 * whenever a day finishes past the user's target to respect a topic boundary.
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
        'w-full min-w-0 max-w-full text-left rounded-md bg-surface border border-border index-card-top p-4 flex flex-col gap-3',
        isToday && 'border-ink ring-1 ring-ink/15',
        isCompleted && 'border-done/45',
        onClick &&
          'transition-colors duration-fast ease-paper hover:bg-surface-2/60 cursor-pointer',
        className,
      )}
    >
      <div className="flex flex-wrap items-start justify-between gap-x-3 gap-y-1.5">
        <div className="flex items-center gap-2 flex-wrap min-w-0">
          <span
            className={cn(
              'font-mono text-[11px] font-semibold tracking-[0.08em] uppercase tabular-nums',
              isToday ? 'text-accent-text' : isCompleted ? 'text-done' : 'text-ink-muted',
            )}
          >
            DAY {paddedDay}
          </span>
          {isToday && (
            <span className="rounded-full bg-accent/15 px-2 py-0.5 font-mono text-[10px] font-medium uppercase tracking-[0.06em] text-accent-text">
              Today
            </span>
          )}
          {scheduledDateLabel && (
            <span className="font-mono text-[11px] text-ink-muted tabular-nums">
              {scheduledDateLabel}
            </span>
          )}
        </div>

        <div className="flex items-center gap-2 shrink-0">
          {isCompleted && (
            <span
              className="inline-flex h-5 w-5 items-center justify-center rounded-full bg-[var(--done-wash)] text-done"
              aria-label="Completed"
            >
              <Check className="h-3 w-3" strokeWidth={2} />
            </span>
          )}
          <span className="font-mono text-[12px] font-medium text-ink tabular-nums">
            {formatDuration(totalDurationSeconds)}
          </span>
        </div>
      </div>

      <div className="min-w-0">
        <h3 className="font-serif text-[clamp(1.05rem,1rem+0.25vw,1.125rem)] font-medium leading-snug text-ink break-words">
          {title}
        </h3>
        {typeof itemCount === 'number' && (
          <p className="mt-0.5 font-mono text-[12px] text-ink-muted tabular-nums">
            {itemCount} {itemCount === 1 ? 'lesson' : 'lessons'}
          </p>
        )}
      </div>

      {children}

      {computedOverflowNote && (
        <div className="flex items-start gap-2 rounded-sm bg-surface-2 border border-border px-2.5 py-2 text-[12px] leading-snug text-ink-muted">
          <Info className="h-3.5 w-3.5 shrink-0 mt-0.5 text-ink-muted" strokeWidth={1.5} />
          <span>{computedOverflowNote}</span>
        </div>
      )}

      {footer && <div className="pt-2 border-t border-dashed border-border">{footer}</div>}
    </Tag>
  );
}
