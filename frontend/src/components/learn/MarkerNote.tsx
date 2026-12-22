import type { ReactNode } from 'react';
import { cn } from '@/lib/cn';
import { TimestampChip } from './TimestampChip';

export interface MarkerNoteProps {
  term: string;
  children: ReactNode;
  timestampSeconds?: number | null;
  onSeek?: (seconds: number) => void;
  className?: string;
}

/**
 * Study note callout with a flat highlighter underline (--highlight-wash)
 * for the key term paired with a clickable TimestampChip.
 */
export function MarkerNote({
  term,
  children,
  timestampSeconds,
  onSeek,
  className,
}: MarkerNoteProps) {
  return (
    <article
      className={cn(
        'min-w-0 max-w-full rounded-md border border-border bg-surface px-3.5 sm:px-4 py-3 text-[15px] leading-relaxed text-ink',
        className,
      )}
    >
      <div className="flex flex-wrap sm:flex-nowrap items-start justify-between gap-x-3 gap-y-1.5">
        <h4 className="min-w-0 flex-1 font-sans text-[14px] font-semibold leading-snug text-ink break-words">
          <span className="marker-underline">{term}</span>
        </h4>
        {typeof timestampSeconds === 'number' && (
          <TimestampChip
            seconds={timestampSeconds}
            onSeek={onSeek}
            className="shrink-0 mt-0.5"
          />
        )}
      </div>
      <div className="mt-1.5 text-[14px] leading-relaxed text-ink-muted">{children}</div>
    </article>
  );
}
