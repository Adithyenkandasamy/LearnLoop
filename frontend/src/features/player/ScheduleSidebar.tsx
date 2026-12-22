import { Link } from 'react-router-dom';
import { Check } from 'lucide-react';
import type { StudyScheduleDTO, TopicDTO } from '@/hooks';
import { formatDuration } from '@/lib/time';
import { cn } from '@/lib/cn';

export function ScheduleSidebar({
  courseId,
  activeLessonId,
  schedule,
  topics,
  onNavigate,
}: {
  courseId: string;
  activeLessonId: string;
  schedule: StudyScheduleDTO | null | undefined;
  topics: TopicDTO[];
  onNavigate?: () => void;
}) {
  if (schedule && schedule.days.length > 0) {
    return (
      <div className="min-w-0 space-y-4">
        {schedule.days.map((day) => (
          <div key={day.id} className="min-w-0 space-y-1.5">
            <div className="flex items-center justify-between gap-2 px-1 min-w-0">
              <span className="font-mono text-[11px] font-semibold uppercase tracking-[0.08em] text-ink-muted tabular-nums whitespace-nowrap">
                DAY {String(day.day_number).padStart(2, '0')}
              </span>
              <span className="font-mono text-[11px] text-ink-muted tabular-nums whitespace-nowrap shrink-0">
                {formatDuration(day.total_duration_seconds)}
              </span>
            </div>
            <ul className="space-y-1 min-w-0">
              {day.items.map((item) => {
                const targetId = item.lesson_id;
                const active = targetId === activeLessonId;
                return (
                  <li key={item.id} className="min-w-0">
                    {targetId ? (
                      <Link
                        to={`/courses/${courseId}/lessons/${targetId}`}
                        onClick={onNavigate}
                        className={cn(
                          'flex items-start gap-2 rounded-sm border px-2.5 py-2 text-[13px] transition-colors min-w-0',
                          active
                            ? 'border-accent bg-accent/10 text-ink font-medium'
                            : 'border-transparent hover:bg-surface-2 text-ink-muted hover:text-ink',
                        )}
                      >
                        <span
                          className={cn(
                            'mt-0.5 flex h-4 w-4 shrink-0 items-center justify-center rounded-full border',
                            item.is_completed
                              ? 'border-done bg-[var(--done-wash)] text-done'
                              : 'border-border',
                          )}
                        >
                          {item.is_completed && <Check className="h-2.5 w-2.5" strokeWidth={2.5} />}
                        </span>
                        <span className="min-w-0 flex-1">
                          <span className="block leading-snug break-words [overflow-wrap:anywhere]">{item.title}</span>
                          <span className="font-mono text-[11px] text-ink-muted tabular-nums">
                            {formatDuration(item.duration_seconds)}
                          </span>
                        </span>
                      </Link>
                    ) : (
                      <div className="min-w-0 px-2.5 py-2 text-[13px] text-ink-muted break-words [overflow-wrap:anywhere]">{item.title}</div>
                    )}
                  </li>
                );
              })}
            </ul>
          </div>
        ))}
      </div>
    );
  }

  return (
    <div className="min-w-0 space-y-3">
      {topics.map((topic, idx) => (
        <div key={topic.id} className="min-w-0 space-y-1">
          <p className="px-1 font-mono text-[11px] uppercase tracking-[0.06em] text-ink-muted tabular-nums break-words [overflow-wrap:anywhere]">
            {String(idx + 1).padStart(2, '0')} · {topic.title}
          </p>
          <ul className="space-y-1 min-w-0">
            {topic.lessons.map((lesson) => {
              const active = lesson.id === activeLessonId;
              return (
                <li key={lesson.id} className="min-w-0">
                  <Link
                    to={`/courses/${courseId}/lessons/${lesson.id}`}
                    onClick={onNavigate}
                    className={cn(
                      'flex items-center justify-between gap-2 rounded-sm border px-2.5 py-2 text-[13px] transition-colors min-w-0',
                      active
                        ? 'border-accent bg-accent/10 text-ink font-medium'
                        : 'border-transparent hover:bg-surface-2 text-ink-muted hover:text-ink',
                    )}
                  >
                    <span className="min-w-0 flex-1 truncate">{lesson.part_label ?? lesson.title}</span>
                    <span className="font-mono text-[11px] tabular-nums shrink-0">
                      {formatDuration(lesson.duration_seconds)}
                    </span>
                  </Link>
                </li>
              );
            })}
          </ul>
        </div>
      ))}
    </div>
  );
}
