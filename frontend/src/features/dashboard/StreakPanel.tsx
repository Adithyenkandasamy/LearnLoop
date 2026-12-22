import { useMemo } from 'react';
import { Shield } from 'lucide-react';
import { Card, FlameIcon } from '@/components/ui';
import { LoopProgressRing, StreakHeatmap } from '@/components/learn';
import type { StreakSummaryResponseDTO } from '@/hooks';
import type { StreakDayCell } from '@/types';
import { cn } from '@/lib/cn';

const DAY_LABELS = ['M', 'T', 'W', 'T', 'F', 'S', 'S'];

function toHeatmapCells(summary: StreakSummaryResponseDTO): StreakDayCell[] {
  const byDate = new Map(summary.heatmap_days.map((d) => [d.local_date, d]));
  const result: StreakDayCell[] = [];
  const [y, m, d] = summary.today_local_date.split('-').map((n) => Number.parseInt(n, 10));
  const today = new Date(y ?? 2026, (m ?? 1) - 1, d ?? 1);

  for (let i = 89; i >= 0; i--) {
    const dt = new Date(today);
    dt.setDate(today.getDate() - i);
    const iso = `${dt.getFullYear()}-${String(dt.getMonth() + 1).padStart(2, '0')}-${String(dt.getDate()).padStart(2, '0')}`;
    const row = byDate.get(iso);
    const mins = row ? Math.round(row.unique_watched_seconds / 60) : 0;
    const goal = row?.goal_minutes ?? summary.daily_goal_minutes;
    const ratio = goal > 0 ? mins / goal : 0;
    const level: StreakDayCell['level'] =
      mins <= 0 ? 0 : ratio >= 1 ? 4 : ratio >= 0.7 ? 3 : ratio >= 0.35 ? 2 : 1;

    result.push({
      local_date: iso,
      watched_minutes: mins,
      goal_minutes: goal,
      level,
      met_goal: row?.goal_met ?? false,
      freeze_used: row?.freeze_used ?? false,
      is_today: iso === summary.today_local_date,
    });
  }
  return result;
}

export function StreakPanel({ summary }: { summary: StreakSummaryResponseDTO }) {
  const cells = useMemo(() => toHeatmapCells(summary), [summary]);
  const ringProgress =
    summary.daily_goal_minutes > 0
      ? Math.min(1, summary.today_watched_minutes / summary.daily_goal_minutes)
      : 0;

  return (
    <Card variant="index" className="p-4 sm:p-5 space-y-4 sm:space-y-5 min-w-0 max-w-full">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex items-center gap-2.5 sm:gap-3 min-w-0">
          <div className="flex h-10 w-10 sm:h-11 sm:w-11 shrink-0 items-center justify-center rounded-sm bg-surface-2 border border-border">
            <FlameIcon size={24} active={summary.current_streak > 0} />
          </div>
          <div className="min-w-0">
            <p className="font-mono text-[11px] uppercase tracking-[0.08em] text-ink-muted">
              Current streak
            </p>
            <p className="font-serif text-[clamp(1.375rem,1.1rem+0.9vw,1.75rem)] leading-none font-medium tabular-nums text-ink break-words">
              {summary.current_streak} {summary.current_streak === 1 ? 'day' : 'days'}
            </p>
          </div>
        </div>
        <div className="shrink-0">
          <LoopProgressRing
            progress={ringProgress}
            size={54}
            showValue
            label={`Daily goal: ${Math.round(summary.today_watched_minutes)} of ${summary.daily_goal_minutes} minutes`}
          />
        </div>
      </div>

      <div className="grid grid-cols-3 gap-2 border-y border-dashed border-border py-3">
        <div className="min-w-0">
          <p className="font-mono text-[10px] uppercase tracking-[0.06em] text-ink-muted">Today</p>
          <p className="font-mono text-[13px] sm:text-[14px] font-medium tabular-nums text-ink break-words">
            {Math.round(summary.today_watched_minutes)}/{summary.daily_goal_minutes}m
          </p>
        </div>
        <div className="min-w-0">
          <p className="font-mono text-[10px] uppercase tracking-[0.06em] text-ink-muted">Longest</p>
          <p className="font-mono text-[13px] sm:text-[14px] font-medium tabular-nums text-ink">
            {summary.longest_streak}d
          </p>
        </div>
        <div className="min-w-0">
          <p className="font-mono text-[10px] uppercase tracking-[0.06em] text-ink-muted">Total</p>
          <p className="font-mono text-[13px] sm:text-[14px] font-medium tabular-nums text-ink">
            {summary.total_learning_days}d
          </p>
        </div>
      </div>

      <div className="space-y-2 min-w-0">
        <div className="flex flex-wrap items-center justify-between gap-2 text-[12px]">
          <span className="font-mono text-[11px] uppercase tracking-[0.06em] text-ink-muted">
            This week
          </span>
          <span className="font-mono text-[11px] tabular-nums text-ink">
            {summary.weekly_days_completed}/{summary.weekly_goal_days} days
          </span>
        </div>
        <div className="grid grid-cols-7 gap-1 sm:gap-1.5">
          {summary.weekly_calendar.map((cell, idx) => (
            <div
              key={cell.local_date}
              title={`${cell.local_date}: ${Math.round(cell.watched_minutes)}m`}
              className={cn(
                'flex flex-col items-center justify-center rounded-sm border py-1.5 font-mono text-[10px] sm:text-[11px] min-w-0',
                cell.goal_met
                  ? 'border-done bg-[var(--done-wash)] text-done font-semibold'
                  : cell.frozen
                    ? 'border-dashed border-ink/50 bg-surface-2 text-ink-muted'
                    : 'border-border bg-bg text-ink-muted',
                cell.is_today && 'ring-1 ring-ink',
              )}
            >
              <span>{DAY_LABELS[idx] ?? '·'}</span>
            </div>
          ))}
        </div>
      </div>

      {summary.freeze_notice && (
        <div className="flex items-start gap-2 rounded-sm bg-surface-2 border border-border px-3 py-2 text-[12px] text-ink-muted min-w-0">
          <Shield className="h-3.5 w-3.5 shrink-0 mt-0.5 text-ink" strokeWidth={1.5} />
          <span className="min-w-0 break-words">{summary.freeze_notice}</span>
        </div>
      )}

      <div className="space-y-1.5 min-w-0">
        <p className="font-mono text-[11px] uppercase tracking-[0.06em] text-ink-muted">
          90-day activity
        </p>
        <div className="max-w-full overflow-x-auto pb-1">
          <StreakHeatmap cells={cells} cellSize={10} />
        </div>
      </div>
    </Card>
  );
}
