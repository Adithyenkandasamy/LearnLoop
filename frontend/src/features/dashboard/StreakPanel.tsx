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
  const hasAnyActivity =
    summary.total_learning_days > 0 || summary.today_watched_minutes > 0;

  return (
    <Card variant="surface" padding="none" className="divide-y divide-border min-w-0 max-w-full overflow-hidden">
      {/* Current streak & daily ring */}
      <div className="p-5 flex items-center justify-between gap-3">
        <div className="flex items-center gap-3 min-w-0">
          <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-sm bg-surface-2">
            <FlameIcon size={22} active={summary.current_streak > 0} />
          </div>
          <div className="min-w-0 space-y-0.5">
            <p className="text-[11px] font-semibold uppercase tracking-[0.06em] text-text-muted">
              Streak
            </p>
            <p className="font-serif text-[26px] leading-none font-medium tabular-nums text-streak-text">
              {summary.current_streak} {summary.current_streak === 1 ? 'day' : 'days'}
            </p>
          </div>
        </div>
        <div className="shrink-0">
          <LoopProgressRing
            progress={ringProgress}
            size={52}
            strokeWidth={4}
            showValue
            label={`Daily goal: ${Math.round(summary.today_watched_minutes)} of ${summary.daily_goal_minutes} minutes`}
          />
        </div>
      </div>

      {/* Key figures */}
      <div className="px-5 py-4 grid grid-cols-3 gap-3">
        <div className="min-w-0 space-y-0.5">
          <p className="text-[12px] text-text-muted">Today</p>
          <p className="text-[14px] font-semibold tabular-nums text-text">
            {Math.round(summary.today_watched_minutes)}/{summary.daily_goal_minutes}m
          </p>
        </div>
        <div className="min-w-0 space-y-0.5">
          <p className="text-[12px] text-text-muted">Longest</p>
          <p className="text-[14px] font-semibold tabular-nums text-text">
            {summary.longest_streak}d
          </p>
        </div>
        <div className="min-w-0 space-y-0.5">
          <p className="text-[12px] text-text-muted">Active days</p>
          <p className="text-[14px] font-semibold tabular-nums text-text">
            {summary.total_learning_days}d
          </p>
        </div>
      </div>

      {/* Weekly calendar */}
      <div className="p-5 space-y-3 min-w-0">
        <div className="flex items-center justify-between gap-2 text-[12px]">
          <span className="font-medium text-text-secondary">This week</span>
          <span className="tabular-nums text-text-muted">
            {summary.weekly_days_completed}/{summary.weekly_goal_days} days
          </span>
        </div>
        <div className="grid grid-cols-7 gap-1.5">
          {summary.weekly_calendar.map((cell, idx) => (
            <div
              key={cell.local_date}
              title={`${cell.local_date}: ${Math.round(cell.watched_minutes)}m`}
              className={cn(
                'flex h-9 items-center justify-center rounded-sm border text-[11px] font-medium min-w-0',
                cell.goal_met
                  ? 'border-success/40 bg-success-soft text-success font-semibold'
                  : cell.frozen
                    ? 'border-dashed border-border-strong bg-surface-2 text-text-muted'
                    : 'border-border bg-bg text-text-muted',
                cell.is_today && 'ring-2 ring-streak ring-offset-1 ring-offset-surface-1',
              )}
            >
              <span>{DAY_LABELS[idx] ?? '·'}</span>
            </div>
          ))}
        </div>
        {summary.freeze_notice && (
          <p className="flex items-start gap-2 pt-1 text-[12px] leading-snug text-text-muted">
            <Shield className="h-4 w-4 shrink-0 mt-0.5 text-text-secondary" strokeWidth={1.75} />
            <span className="min-w-0 break-words">{summary.freeze_notice}</span>
          </p>
        )}
      </div>

      {/* 90-day activity heatmap */}
      <div className="p-5 space-y-2.5 min-w-0">
        <div className="flex items-center justify-between gap-2">
          <p className="text-[12px] font-medium text-text-secondary">90-day activity</p>
          {!hasAnyActivity && (
            <span className="text-[11px] text-text-muted">Starts with your first lesson</span>
          )}
        </div>
        <div className="max-w-full overflow-x-auto scrollbar-thin pb-1">
          <StreakHeatmap cells={cells} cellSize={10} />
        </div>
      </div>
    </Card>
  );
}
