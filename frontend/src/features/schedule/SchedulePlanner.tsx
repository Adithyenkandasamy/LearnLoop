import { useState, type DragEvent } from 'react';
import { Link } from 'react-router-dom';
import { GripVertical, RotateCcw } from 'lucide-react';
import { Button, Card, Select } from '@/components/ui';
import { DayCard } from '@/components/learn';
import {
  extractApiErrorMessage,
  formatShortDate,
  useScheduleMutations,
  type StudyScheduleDTO,
} from '@/hooks';
import { formatDuration } from '@/lib/time';
import { useUiStore } from '@/stores/uiStore';
import { cn } from '@/lib/cn';

const WEEKDAYS = [
  { id: 0, label: 'Mon' },
  { id: 1, label: 'Tue' },
  { id: 2, label: 'Wed' },
  { id: 3, label: 'Thu' },
  { id: 4, label: 'Fri' },
  { id: 5, label: 'Sat' },
  { id: 6, label: 'Sun' },
];

export function SchedulePlanner({
  courseId,
  schedule,
  defaultTargetMinutes,
  hasTopics,
}: {
  courseId: string;
  schedule: StudyScheduleDTO | null | undefined;
  defaultTargetMinutes: number;
  hasTopics: boolean;
}) {
  const mutations = useScheduleMutations(courseId);
  const pushToast = useUiStore((s) => s.pushToast);

  const [target, setTarget] = useState(schedule?.target_daily_minutes ?? defaultTargetMinutes);
  const [weekdays, setWeekdays] = useState<number[]>([0, 1, 2, 3, 4]);
  const [draggingTopicId, setDraggingTopicId] = useState<string | null>(null);
  const [dropDay, setDropDay] = useState<number | null>(null);

  const toggleWeekday = (id: number) => {
    setWeekdays((prev) =>
      prev.includes(id) ? (prev.length > 1 ? prev.filter((d) => d !== id) : prev) : [...prev, id].sort(),
    );
  };

  const handleGenerate = async () => {
    try {
      await mutations.generate.mutateAsync({
        target_daily_minutes: target,
        study_weekdays: weekdays,
        recompute_uncompleted_only: Boolean(schedule),
      });
      pushToast({ title: schedule ? 'Uncompleted days updated' : 'Study schedule created', tone: 'success' });
    } catch (err) {
      pushToast({ title: 'Could not build schedule', description: extractApiErrorMessage(err), tone: 'danger' });
    }
  };

  const handleMove = async (topicId: string, targetDayNumber: number) => {
    try {
      await mutations.moveTopic.mutateAsync({ topic_id: topicId, target_day_number: targetDayNumber });
      pushToast({ title: `Moved topic to Day ${targetDayNumber}`, tone: 'success' });
    } catch (err) {
      pushToast({ title: 'Could not move topic', description: extractApiErrorMessage(err), tone: 'danger' });
    }
  };

  const handleDrop = (e: DragEvent, dayNumber: number) => {
    e.preventDefault();
    const topicId = e.dataTransfer.getData('text/plain') || draggingTopicId;
    setDropDay(null);
    setDraggingTopicId(null);
    if (topicId) void handleMove(topicId, dayNumber);
  };

  if (!hasTopics) {
    return (
      <Card variant="index" className="p-6 text-center">
        <p className="text-[14px] text-ink-muted">
          Add or generate course topics first before building a daily schedule.
        </p>
      </Card>
    );
  }

  return (
    <div className="space-y-6">
      <Card variant="subtle" className="p-4 space-y-4 min-w-0">
        <div className="flex flex-col lg:flex-row lg:items-end justify-between gap-4 min-w-0">
          <div className="space-y-2 min-w-0">
            <p className="font-mono text-[11px] uppercase tracking-[0.08em] text-ink-muted">
              Daily target (minutes)
            </p>
            <div className="flex flex-wrap gap-2">
              {[20, 30, 45, 60, 90, 120].map((m) => (
                <button
                  key={m}
                  type="button"
                  onClick={() => setTarget(m)}
                  className={cn(
                    'rounded-sm border px-3 py-1.5 font-mono text-[13px] tabular-nums transition-colors',
                    target === m
                      ? 'border-ink bg-surface text-ink font-medium'
                      : 'border-border bg-bg text-ink-muted hover:text-ink',
                  )}
                >
                  {m}m
                </button>
              ))}
            </div>
          </div>

          <div className="space-y-2">
            <p className="font-mono text-[11px] uppercase tracking-[0.08em] text-ink-muted">
              Study days
            </p>
            <div className="flex flex-wrap gap-1.5">
              {WEEKDAYS.map((day) => (
                <button
                  key={day.id}
                  type="button"
                  onClick={() => toggleWeekday(day.id)}
                  className={cn(
                    'rounded-sm border px-2.5 py-1.5 font-mono text-[12px] transition-colors',
                    weekdays.includes(day.id)
                      ? 'border-ink bg-surface text-ink font-medium'
                      : 'border-border bg-bg text-ink-muted hover:text-ink',
                  )}
                >
                  {day.label}
                </button>
              ))}
            </div>
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-end gap-2 border-t border-dashed border-border pt-3">
          {schedule && (
            <Button
              size="sm"
              variant="ghost"
              loading={mutations.reset.isPending}
              leftIcon={<RotateCcw className="h-3.5 w-3.5" strokeWidth={1.5} />}
              onClick={() => mutations.reset.mutate()}
            >
              Reset plan
            </Button>
          )}
          <Button size="sm" variant="primary" loading={mutations.generate.isPending} onClick={handleGenerate}>
            {schedule ? 'Update remaining days' : 'Generate schedule'}
          </Button>
        </div>
      </Card>

      {schedule && (
        <div className="grid grid-cols-1 md:grid-cols-2 2xl:grid-cols-3 gap-4 min-w-0">
          {schedule.days.map((day) => (
            <div
              key={day.id}
              onDragOver={(e) => {
                e.preventDefault();
                setDropDay(day.day_number);
              }}
              onDragLeave={() => setDropDay(null)}
              onDrop={(e) => handleDrop(e, day.day_number)}
              className={cn('rounded-md min-w-0 transition-all', dropDay === day.day_number && 'ring-2 ring-accent')}
            >
              <DayCard
                dayNumber={day.day_number}
                title={day.title}
                totalDurationSeconds={day.total_duration_seconds}
                targetDurationSeconds={schedule.target_daily_minutes * 60}
                itemCount={day.items.length}
                scheduledDateLabel={formatShortDate(day.scheduled_date)}
                overflowNote={day.is_overflow ? day.explanation : null}
                isCompleted={day.status === 'completed'}
              >
                <div className="space-y-2 min-w-0">
                  {day.items.map((item) => (
                    <div
                      key={item.id}
                      draggable={!item.is_completed}
                      onDragStart={(e) => {
                        e.dataTransfer.setData('text/plain', item.topic_id);
                        setDraggingTopicId(item.topic_id);
                      }}
                      className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 rounded-sm border border-border bg-bg px-2.5 py-2 text-[13px] min-w-0"
                    >
                      <div className="flex items-center gap-2 min-w-0 flex-1">
                        {!item.is_completed && (
                          <GripVertical className="h-3.5 w-3.5 shrink-0 text-ink-muted cursor-grab" strokeWidth={1.5} />
                        )}
                        <div className="min-w-0 flex-1">
                          {item.lesson_id ? (
                            <Link
                              to={`/courses/${courseId}/lessons/${item.lesson_id}`}
                              className="block break-words sm:truncate font-medium text-ink hover:text-accent-text"
                            >
                              {item.title}
                            </Link>
                          ) : (
                            <span className="block break-words sm:truncate font-medium text-ink">{item.title}</span>
                          )}
                          <span className="font-mono text-[11px] text-ink-muted tabular-nums">
                            {formatDuration(item.duration_seconds)}
                          </span>
                        </div>
                      </div>
                      {!item.is_completed && schedule.days.length > 1 && (
                        <Select
                          aria-label={`Move ${item.title} to another day`}
                          containerClassName="w-full sm:w-[min(100%,6.5rem)] shrink-0"
                          className="h-8 text-[12px] py-0 pl-2 pr-7"
                          value={String(day.day_number)}
                          onChange={(e) => void handleMove(item.topic_id, Number(e.target.value))}
                          options={schedule.days.map((d) => ({
                            value: String(d.day_number),
                            label: `Day ${d.day_number}`,
                          }))}
                        />
                      )}
                    </div>
                  ))}
                </div>
              </DayCard>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
