import { TimestampChip } from '@/components/learn';
import { cn } from '@/lib/cn';
import type { ParsedTimestamp, TimelineEntry } from './timesTimeline';

export interface TimelineEntryCardProps {
  entry: TimelineEntry;
  onSeek?: (seconds: number) => void;
  isActive?: boolean;
  className?: string;
}

function renderTimestampPill(
  timestamp: ParsedTimestamp | null,
  onSeek?: (seconds: number) => void,
) {
  if (!timestamp || !timestamp.valid) {
    return (
      <span className="inline-flex shrink-0 items-center whitespace-nowrap rounded-sm border border-border bg-surface-2/70 px-1.5 py-0.5 font-mono text-[12px] leading-4 tabular-nums text-ink-muted">
        --:--
      </span>
    );
  }

  if (timestamp.kind === 'seconds' && timestamp.seconds !== null) {
    return (
      <TimestampChip
        seconds={timestamp.seconds}
        label={timestamp.label}
        onSeek={onSeek}
        className="border-border bg-surface-2"
      />
    );
  }

  return (
    <span className="inline-flex shrink-0 items-center whitespace-nowrap rounded-sm border border-border bg-surface-2 px-1.5 py-0.5 font-mono text-[12px] leading-4 tabular-nums text-ink">
      {timestamp.label}
    </span>
  );
}

/**
 * Compact two-line timeline card for the Study Companion Times tab.
 * Line 1: Truncated event title with full hover tooltip.
 * Line 2: Start -> End (or LIVE) pills on the left, duration badge pinned right.
 */
export function TimelineEntryCard({
  entry,
  onSeek,
  isActive = false,
  className,
}: TimelineEntryCardProps) {
  return (
    <article
      data-active={isActive ? 'true' : undefined}
      aria-current={isActive ? 'time' : undefined}
      className={cn(
        'w-full min-w-0 max-w-full rounded-sm border px-3 py-2 transition-colors duration-fast ease-paper',
        isActive
          ? 'border-border border-l-2 border-l-accent bg-surface-2/60'
          : 'border-border bg-surface hover:bg-surface-2/40',
        className,
      )}
    >
      <p
        title={entry.title}
        className="min-w-0 truncate text-[13px] font-medium leading-snug text-ink"
      >
        {entry.title}
      </p>

      <div className="mt-1.5 flex min-w-0 flex-wrap items-center justify-between gap-x-2 gap-y-1.5">
        <div className="inline-flex min-w-0 flex-wrap items-center gap-1.5">
          {renderTimestampPill(entry.start, onSeek)}
          <span aria-hidden="true" className="shrink-0 text-[12px] text-ink-muted/70">
            →
          </span>
          {entry.isLive ? (
            <span className="inline-flex shrink-0 items-center gap-1.5 whitespace-nowrap rounded-sm border border-accent/35 bg-accent/10 px-1.5 py-0.5 font-mono text-[11px] leading-4 text-accent-text">
              <span
                aria-hidden="true"
                className="h-1.5 w-1.5 rounded-full bg-accent motion-safe:animate-pulse"
              />
              LIVE
            </span>
          ) : (
            renderTimestampPill(entry.end, onSeek)
          )}
        </div>

        {entry.durationLabel !== null && (
          <span className="ml-auto shrink-0 whitespace-nowrap rounded-sm border border-border/80 bg-surface-2/80 px-1.5 py-0.5 font-mono text-[11px] leading-4 tabular-nums text-ink-muted">
            {entry.durationLabel}
          </span>
        )}
      </div>
    </article>
  );
}
