import { useMemo } from 'react';
import { cn } from '@/lib/cn';
import type { StreakDayCell } from '@/types';

export interface StreakHeatmapProps {
  cells: StreakDayCell[];
  cellSize?: number;
  className?: string;
}

const LEVEL_CLASSES: Record<StreakDayCell['level'], string> = {
  0: 'bg-[var(--heatmap-0)]',
  1: 'bg-[var(--heatmap-1)]',
  2: 'bg-[var(--heatmap-2)]',
  3: 'bg-[var(--heatmap-3)]',
  4: 'bg-[var(--heatmap-4)]',
};

const MONTH_NAMES = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

function parseLocalDate(isoDate: string): Date {
  const [y, m, d] = isoDate.split('-').map((n) => Number.parseInt(n, 10));
  return new Date(y ?? 2026, (m ?? 1) - 1, d ?? 1);
}

/**
 * GitHub-inspired consistency grid tailored to Paper & Ink:
 * square cells (never circles), 3px gap, 5 accent tints, crisp today outline, mono month labels.
 */
export function StreakHeatmap({ cells, cellSize = 12, className }: StreakHeatmapProps) {
  const { columns, monthLabels } = useMemo(() => {
    if (cells.length === 0) {
      return { columns: [] as Array<Array<StreakDayCell | null>>, monthLabels: [] as Array<{ colIndex: number; label: string }> };
    }

    const sorted = [...cells].sort((a, b) => a.local_date.localeCompare(b.local_date));
    const first = sorted[0];
    const leadingBlanks = first ? parseLocalDate(first.local_date).getDay() : 0;

    const padded: Array<StreakDayCell | null> = [
      ...Array.from({ length: leadingBlanks }, () => null),
      ...sorted,
    ];

    const cols: Array<Array<StreakDayCell | null>> = [];
    for (let i = 0; i < padded.length; i += 7) {
      cols.push(padded.slice(i, i + 7));
    }

    const labels: Array<{ colIndex: number; label: string }> = [];
    let lastMonth = -1;
    cols.forEach((col, colIndex) => {
      const firstCell = col.find((c): c is StreakDayCell => c !== null);
      if (!firstCell) return;
      const month = parseLocalDate(firstCell.local_date).getMonth();
      if (month !== lastMonth) {
        const label = MONTH_NAMES[month] ?? '';
        if (labels.length === 0 || colIndex - (labels[labels.length - 1]?.colIndex ?? 0) >= 2) {
          labels.push({ colIndex, label });
        }
        lastMonth = month;
      }
    });

    return { columns: cols, monthLabels: labels };
  }, [cells]);

  if (columns.length === 0) {
    return (
      <p className={cn('font-mono text-[12px] text-ink-muted', className)}>
        No learning activity yet.
      </p>
    );
  }

  const colStep = cellSize + 3;

  return (
    <div className={cn('flex w-full min-w-0 max-w-full flex-col gap-1.5', className)}>
      <div className="w-full max-w-full overflow-x-auto overscroll-x-contain pb-1">
        <div className="inline-flex min-w-max flex-col gap-1.5">
          <div className="relative h-4" style={{ width: columns.length * colStep }}>
            {monthLabels.map((m) => (
              <span
                key={`${m.label}-${m.colIndex}`}
                style={{ left: m.colIndex * colStep }}
                className="absolute top-0 font-mono text-[10px] uppercase tracking-[0.04em] text-ink-muted select-none"
              >
                {m.label}
              </span>
            ))}
          </div>

          <div className="flex gap-[3px]" role="grid" aria-label="Daily learning heatmap">
            {columns.map((col, colIdx) => (
              <div key={colIdx} className="flex flex-col gap-[3px]" role="row">
                {col.map((cell, rowIdx) => {
                  if (!cell) {
                    return (
                      <span
                        key={`empty-${colIdx}-${rowIdx}`}
                        style={{ width: cellSize, height: cellSize }}
                        aria-hidden="true"
                      />
                    );
                  }

                  const title = cell.freeze_used
                    ? `${cell.local_date}: streak freeze used (${cell.watched_minutes}m)`
                    : `${cell.local_date}: ${cell.watched_minutes}m / ${cell.goal_minutes}m goal`;

                  return (
                    <span
                      key={cell.local_date}
                      role="gridcell"
                      title={title}
                      aria-label={title}
                      style={{ width: cellSize, height: cellSize }}
                      className={cn(
                        'block rounded-[2px] border border-transparent transition-colors duration-fast',
                        LEVEL_CLASSES[cell.level],
                        cell.freeze_used && 'border-dashed border-border-strong',
                        cell.is_today && 'outline outline-2 outline-offset-[1px] outline-accent',
                      )}
                    />
                  );
                })}
              </div>
            ))}
          </div>
        </div>
      </div>

      <div className="flex items-center justify-end gap-1.5 font-mono text-[10px] text-ink-muted">
        <span>Less</span>
        {([0, 1, 2, 3, 4] as const).map((lvl) => (
          <span
            key={lvl}
            style={{ width: 10, height: 10 }}
            className={cn('inline-block rounded-[2px]', LEVEL_CLASSES[lvl])}
            aria-hidden="true"
          />
        ))}
        <span>More</span>
      </div>
    </div>
  );
}
