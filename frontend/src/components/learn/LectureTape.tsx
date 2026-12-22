import { useState } from 'react';
import { cn } from '@/lib/cn';
import { formatDuration, formatTimeRange } from '@/lib/time';

export interface LectureTapeSegment {
  id: string;
  title: string;
  startSeconds: number;
  endSeconds: number;
  dayNumber: number;
  isCompleted?: boolean;
}

export interface LectureTapeProps {
  segments: LectureTapeSegment[];
  totalDurationSeconds?: number;
  activeSegmentId?: string | null;
  onSegmentClick?: (segment: LectureTapeSegment) => void;
  /** Shows a muted equal-chunk comparison strip above the real topic-boundary tape (landing hero). */
  comparisonMode?: boolean;
  comparisonChunkCount?: number;
  showDayLegend?: boolean;
  heightClass?: string;
  className?: string;
}

const DAY_TINT_CLASSES = [
  'bg-[var(--tape-0)]',
  'bg-[var(--tape-1)]',
  'bg-[var(--tape-2)]',
  'bg-[var(--tape-3)]',
  'bg-[var(--tape-4)]',
];

/**
 * Horizontal timeline bar sized proportionally by REAL topic durations,
 * split at topic boundaries, tinted softly by scheduled study day.
 */
export function LectureTape({
  segments,
  totalDurationSeconds,
  activeSegmentId,
  onSegmentClick,
  comparisonMode = false,
  comparisonChunkCount = 4,
  showDayLegend = false,
  heightClass = 'h-10',
  className,
}: LectureTapeProps) {
  const [hovered, setHovered] = useState<LectureTapeSegment | null>(null);

  const computedTotal =
    totalDurationSeconds && totalDurationSeconds > 0
      ? totalDurationSeconds
      : segments.reduce((sum, seg) => sum + Math.max(1, seg.endSeconds - seg.startSeconds), 0);

  const safeTotal = Math.max(1, computedTotal);
  const uniqueDays = Array.from(new Set(segments.map((s) => s.dayNumber))).sort((a, b) => a - b);
  const scrollMinWidth =
    segments.length > 6 ? `${Math.min(segments.length * 2.25, 42)}rem` : undefined;

  return (
    <div className={cn('w-full min-w-0 max-w-full flex flex-col gap-2', className)}>
      {comparisonMode && (
        <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-0.5 text-[11px] font-mono uppercase tracking-[0.06em] text-ink-muted">
          <span>Naive time split (cuts mid-idea)</span>
          <span className="tabular-nums shrink-0">{comparisonChunkCount} equal cuts</span>
        </div>
      )}

      <div className="w-full max-w-full overflow-x-auto overscroll-x-contain pb-0.5">
        <div className="flex w-full flex-col gap-2" style={scrollMinWidth ? { minWidth: scrollMinWidth } : undefined}>
          {comparisonMode && (
            <div
              className="flex h-6 w-full overflow-hidden rounded-sm border border-dashed border-border bg-surface-2"
              aria-hidden="true"
            >
              {Array.from({ length: comparisonChunkCount }).map((_, idx) => (
                <div
                  key={idx}
                  className={cn(
                    'h-full flex-1 flex items-center justify-center font-mono text-[10px] text-ink-muted',
                    idx > 0 && 'border-l border-dashed border-danger/55',
                  )}
                >
                  {formatDuration(safeTotal / comparisonChunkCount, 'compact')}
                </div>
              ))}
            </div>
          )}

          {comparisonMode && (
            <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-0.5 text-[11px] font-mono uppercase tracking-[0.06em] text-ink">
              <span>Kramet Learn topic tape (ends at concept boundaries)</span>
              <span className="tabular-nums shrink-0">{uniqueDays.length} days</span>
            </div>
          )}

          <div
            className={cn(
              'relative flex w-full overflow-hidden rounded-sm border border-ink/25 bg-surface-2',
              heightClass,
            )}
            role="list"
            aria-label="Lecture topic timeline"
            onMouseLeave={() => setHovered(null)}
          >
            {segments.map((seg, idx) => {
              const dur = Math.max(1, seg.endSeconds - seg.startSeconds);
              const widthPct = (dur / safeTotal) * 100;
              const tintClass =
                DAY_TINT_CLASSES[(Math.max(1, seg.dayNumber) - 1) % DAY_TINT_CLASSES.length];
              const isActive = seg.id === activeSegmentId;
              const isDayBoundary = idx > 0 && segments[idx - 1]?.dayNumber !== seg.dayNumber;

              return (
                <button
                  key={seg.id}
                  type="button"
                  role="listitem"
                  onMouseEnter={() => setHovered(seg)}
                  onFocus={() => setHovered(seg)}
                  onBlur={() => setHovered(null)}
                  onClick={() => onSegmentClick?.(seg)}
                  style={{ width: `${widthPct}%` }}
                  aria-label={`Day ${seg.dayNumber}: ${seg.title}, ${formatTimeRange(seg.startSeconds, seg.endSeconds)}`}
                  className={cn(
                    'relative h-full min-w-[6px] transition-opacity duration-fast ease-paper focus:outline-none focus-visible:z-10 focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-accent',
                    tintClass,
                    idx > 0 && (isDayBoundary ? 'border-l-2 border-l-ink/60' : 'border-l border-l-border'),
                    isActive && 'ring-2 ring-inset ring-accent',
                    seg.isCompleted && 'after:absolute after:inset-x-0 after:bottom-0 after:h-[3px] after:bg-done',
                    hovered && hovered.id !== seg.id ? 'opacity-65' : 'opacity-100',
                    onSegmentClick ? 'cursor-pointer' : 'cursor-default',
                  )}
                />
              );
            })}
          </div>
        </div>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1 min-h-[20px] text-[12px]">
        {hovered ? (
          <div className="flex items-center gap-2 min-w-0 max-w-full">
            <span className="font-mono text-[11px] font-medium uppercase text-accent-text shrink-0 tabular-nums">
              D{String(hovered.dayNumber).padStart(2, '0')}
            </span>
            <span className="truncate font-medium text-ink">{hovered.title}</span>
            <span className="font-mono text-[11px] text-ink-muted shrink-0 tabular-nums">
              {formatTimeRange(hovered.startSeconds, hovered.endSeconds)}
            </span>
          </div>
        ) : (
          <span className="font-mono text-[11px] text-ink-muted tabular-nums">
            {segments.length} topics · {formatDuration(safeTotal)}
          </span>
        )}

        {showDayLegend && uniqueDays.length > 0 && (
          <div className="hidden sm:flex flex-wrap items-center gap-2 shrink-0">
            {uniqueDays.slice(0, 6).map((day) => (
              <span key={day} className="inline-flex items-center gap-1 font-mono text-[11px] text-ink-muted tabular-nums">
                <span
                  className={cn(
                    'inline-block h-2.5 w-2.5 rounded-[2px] border border-ink/20',
                    DAY_TINT_CLASSES[(Math.max(1, day) - 1) % DAY_TINT_CLASSES.length],
                  )}
                  aria-hidden="true"
                />
                D{String(day).padStart(2, '0')}
              </span>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
