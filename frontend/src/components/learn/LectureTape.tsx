import { useRef, useState, type CSSProperties } from 'react';
import { useInViewOnce } from '@/hooks/useInViewOnce';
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

/**
 * Horizontal timeline bar sized proportionally by REAL topic durations,
 * split at topic boundaries with a clear 2px gap between segments.
 * Completed = --success, Current = --accent, Upcoming = --progress-upcoming.
 *
 * Renders three permanent rows (bar track, single-line detail, meta + legend)
 * so hovering or focusing a segment never shifts layout height.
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
  const [hoveredId, setHoveredId] = useState<string | null>(null);
  const trackRef = useRef<HTMLDivElement>(null);
  const inView = useInViewOnce(trackRef);

  const computedTotal =
    totalDurationSeconds && totalDurationSeconds > 0
      ? totalDurationSeconds
      : segments.reduce((sum, seg) => sum + Math.max(1, seg.endSeconds - seg.startSeconds), 0);

  const safeTotal = Math.max(1, computedTotal);
  const uniqueDays = Array.from(new Set(segments.map((s) => s.dayNumber))).sort((a, b) => a - b);
  const scrollMinWidth =
    segments.length > 6 ? `${Math.min(segments.length * 2.25, 42)}rem` : undefined;

  const hoveredSeg = hoveredId ? segments.find((s) => s.id === hoveredId) ?? null : null;
  const activeSeg = activeSegmentId ? segments.find((s) => s.id === activeSegmentId) ?? null : null;
  const displaySeg = hoveredSeg ?? activeSeg ?? segments[0] ?? null;

  return (
    <div className={cn('w-full min-w-0 max-w-full flex flex-col', className)}>
      {comparisonMode && (
        <div className="mb-2 flex flex-wrap items-center justify-between gap-x-3 gap-y-0.5 text-[11px] font-mono uppercase tracking-[0.06em] text-text-muted">
          <span>Naive time split (cuts mid-idea)</span>
          <span className="tabular-nums shrink-0">{comparisonChunkCount} equal cuts</span>
        </div>
      )}

      {/* Row 1: Scroll wrapper with breathing room so the 3px focus ring is never clipped */}
      <div className="w-full max-w-full overflow-x-auto overscroll-x-contain py-1 px-[3px] -mx-[3px]">
        <div
          className="flex w-full flex-col gap-2"
          style={scrollMinWidth ? { minWidth: scrollMinWidth } : undefined}
        >
          {comparisonMode && (
            <div
              className="flex h-6 w-full overflow-hidden rounded-sm border border-dashed border-border-strong bg-surface-2"
              aria-hidden="true"
            >
              {Array.from({ length: comparisonChunkCount }).map((_, idx) => (
                <div
                  key={idx}
                  className={cn(
                    'h-full flex-1 flex items-center justify-center font-mono text-[10px] text-text-muted tabular-nums',
                    idx > 0 && 'border-l border-dashed border-danger/55',
                  )}
                >
                  {formatDuration(safeTotal / comparisonChunkCount, 'compact')}
                </div>
              ))}
            </div>
          )}

          {comparisonMode && (
            <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-0.5 text-[11px] font-mono uppercase tracking-[0.06em] text-text">
              <span>Kramet Learn topic tape (ends at concept boundaries)</span>
              <span className="tabular-nums shrink-0">{uniqueDays.length} days</span>
            </div>
          )}

          <div
            ref={trackRef}
            className={cn('relative flex w-full shrink-0 gap-[2px]', heightClass)}
            role="list"
            aria-label="Lecture topic timeline"
            onMouseLeave={() => setHoveredId(null)}
          >
            {segments.map((seg, idx) => {
              const dur = Math.max(1, seg.endSeconds - seg.startSeconds);
              const widthPct = (dur / safeTotal) * 100;
              const isActive = seg.id === activeSegmentId;
              const isDayBoundary = idx > 0 && segments[idx - 1]?.dayNumber !== seg.dayNumber;
              const isFirst = idx === 0;
              const isLast = idx === segments.length - 1;
              const segStyle = {
                width: `${widthPct}%`,
                '--kl-delay': `${idx * 60}ms`,
              } as CSSProperties;

              return (
                <button
                  key={seg.id}
                  type="button"
                  role="listitem"
                  onMouseEnter={() => setHoveredId(seg.id)}
                  onFocus={() => setHoveredId(seg.id)}
                  onBlur={() => setHoveredId(null)}
                  onClick={() => onSegmentClick?.(seg)}
                  style={segStyle}
                  aria-label={`Day ${seg.dayNumber}: ${seg.title}, ${formatTimeRange(seg.startSeconds, seg.endSeconds)}`}
                  className={cn(
                    'relative h-full min-w-[6px] transition-[filter,opacity] duration-150 hover:brightness-110',
                    'focus-visible:outline-none focus-visible:z-10 focus-visible:shadow-ring',
                    isFirst && 'rounded-l-[6px]',
                    isLast && 'rounded-r-[6px]',
                    !isFirst && !isLast && 'rounded-[2px]',
                    isActive
                      ? 'bg-accent'
                      : seg.isCompleted
                        ? 'bg-success'
                        : 'bg-progress-upcoming',
                    isDayBoundary && 'ml-[2px]',
                    inView && 'kl-seg-animate',
                    hoveredId && hoveredId !== seg.id ? 'opacity-65' : 'opacity-100',
                    onSegmentClick ? 'cursor-pointer' : 'cursor-default',
                  )}
                />
              );
            })}
          </div>
        </div>
      </div>

      {/* Row 2: Permanent single-line detail row (never mounts/unmounts on hover) */}
      <div className="mt-2 flex h-5 min-w-0 items-center gap-2 text-[12px] leading-5">
        {displaySeg && (
          <>
            <span className="font-mono text-[11px] font-semibold uppercase text-accent-text shrink-0 tabular-nums">
              D{String(displaySeg.dayNumber).padStart(2, '0')}
            </span>
            <span className="min-w-0 flex-1 truncate font-medium text-text" title={displaySeg.title}>
              {displaySeg.title}
            </span>
            <span className="font-mono text-[11px] text-text-muted shrink-0 tabular-nums">
              {formatTimeRange(displaySeg.startSeconds, displaySeg.endSeconds)}
            </span>
          </>
        )}
      </div>

      {/* Row 3: Permanent meta + legend row (content never depends on hover) */}
      <div className="mt-2 flex min-h-5 flex-wrap items-center justify-between gap-x-4 gap-y-1 text-[12px]">
        <span className="font-mono text-[11px] text-text-muted tabular-nums shrink-0">
          {segments.length} topics · {formatDuration(safeTotal)}
        </span>

        {showDayLegend && uniqueDays.length > 0 && (
          <div className="flex flex-wrap items-center gap-x-3.5 gap-y-1 shrink-0 text-[11px] text-text-muted">
            <span className="inline-flex items-center gap-1.5">
              <span className="inline-block h-2.5 w-2.5 rounded-[3px] bg-success" aria-hidden="true" />
              Completed
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="inline-block h-2.5 w-2.5 rounded-[3px] bg-accent" aria-hidden="true" />
              Current
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="inline-block h-2.5 w-2.5 rounded-[3px] bg-progress-upcoming border border-border-strong" aria-hidden="true" />
              Upcoming
            </span>
          </div>
        )}
      </div>
    </div>
  );
}
