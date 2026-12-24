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
 * Clean editorial note section with plain semibold heading (never hyperlink-styled)
 * paired with an optional clickable TimestampChip.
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
        'min-w-0 max-w-full rounded-card border border-border bg-surface-1 px-4 py-3.5 text-[15px] leading-[1.65] text-text-secondary',
        className,
      )}
    >
      <div className="flex flex-wrap sm:flex-nowrap items-start justify-between gap-x-3 gap-y-1.5">
        <h4 className="min-w-0 flex-1 font-sans text-[14px] font-semibold leading-snug text-text break-words">
          {term}
        </h4>
        {typeof timestampSeconds === 'number' && (
          <TimestampChip
            seconds={timestampSeconds}
            onSeek={onSeek}
            className="shrink-0 mt-0.5"
          />
        )}
      </div>
      <div className="mt-2 text-[15px] leading-[1.65] text-text-secondary">{children}</div>
    </article>
  );
}
