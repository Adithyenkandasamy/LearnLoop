import { Link } from 'react-router-dom';
import { ArrowRight, BookOpen, Plus } from 'lucide-react';
import { AppShell } from '@/components/layout';
import { Button, Card, Chip, Skeleton } from '@/components/ui';
import { StreakPanel } from '@/features/dashboard/StreakPanel';
import { useCourses, useCurrentUser, useStreaks } from '@/hooks';
import { formatDuration } from '@/lib/time';

const STATUS_TONE: Record<string, 'neutral' | 'done' | 'accent' | 'danger'> = {
  ready: 'done',
  processing: 'accent',
  pending: 'accent',
  needs_transcript: 'neutral',
  failed: 'danger',
  archived: 'neutral',
};

export function DashboardPage() {
  const { data: user } = useCurrentUser();
  const { data: courses, isLoading: coursesLoading, error: coursesError } = useCourses();
  const { data: streaks, isLoading: streaksLoading } = useStreaks(90);

  const firstName = user?.display_name?.split(' ')[0] ?? 'learner';
  const activeCourses = courses ?? [];

  return (
    <AppShell>
      <div className="space-y-8">
        <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4 border-b border-border pb-5">
          <div className="space-y-1">
            <p className="font-mono text-[11px] uppercase tracking-[0.08em] text-ink-muted">
              Study desk
            </p>
            <h1 className="font-serif text-[32px] sm:text-[36px] font-medium leading-tight tracking-[-0.02em] text-ink">
              Welcome back, {firstName}
            </h1>
          </div>
          <Link to="/courses/new">
            <Button variant="primary" leftIcon={<Plus className="h-4 w-4" strokeWidth={2} />}>
              New course
            </Button>
          </Link>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
          <div className="lg:col-span-8 space-y-6">
            <section className="space-y-3">
              <div className="flex items-center justify-between">
                <h2 className="font-serif text-[22px] font-medium text-ink">My courses</h2>
                <span className="font-mono text-[12px] text-ink-muted tabular-nums">
                  {activeCourses.length} {activeCourses.length === 1 ? 'course' : 'courses'}
                </span>
              </div>

              {coursesLoading ? (
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  <Skeleton className="h-44 w-full" />
                  <Skeleton className="h-44 w-full" />
                </div>
              ) : coursesError ? (
                <Card className="p-5 border-danger/40">
                  <p className="text-[14px] text-danger">
                    Could not load your courses. Make sure the backend API is running.
                  </p>
                </Card>
              ) : activeCourses.length === 0 ? (
                <Card variant="index" className="p-8 text-center space-y-4">
                  <div className="mx-auto flex h-11 w-11 items-center justify-center rounded-sm bg-surface-2 border border-border text-ink-muted">
                    <BookOpen className="h-5 w-5" strokeWidth={1.5} />
                  </div>
                  <div className="space-y-1 max-w-md mx-auto">
                    <h3 className="font-serif text-[22px] font-medium text-ink">
                      Your desk is clear
                    </h3>
                    <p className="text-[14px] text-ink-muted">
                      Paste a YouTube lecture or playlist link, attach a transcript, and Kramet Learn
                      will organize topics into a day-by-day study plan.
                    </p>
                  </div>
                  <Link to="/courses/new" className="inline-block">
                    <Button variant="primary" rightIcon={<ArrowRight className="h-4 w-4" strokeWidth={1.5} />}>
                      Add your first lecture
                    </Button>
                  </Link>
                </Card>
              ) : (
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  {activeCourses.map((course) => (
                    <Link key={course.id} to={`/courses/${course.id}`} className="group block">
                      <Card
                        variant="surface"
                        className="h-full overflow-hidden flex flex-col transition-colors duration-fast hover:border-ink/50"
                      >
                        {course.thumbnail_url ? (
                          <div className="aspect-video w-full overflow-hidden border-b border-border bg-surface-2">
                            <img
                              src={course.thumbnail_url}
                              alt=""
                              className="h-full w-full object-cover"
                            />
                          </div>
                        ) : (
                          <div className="aspect-video w-full border-b border-border bg-surface-2 flex items-center justify-center text-ink-muted">
                            <BookOpen className="h-6 w-6" strokeWidth={1.5} />
                          </div>
                        )}
                        <div className="p-4 flex-1 flex flex-col justify-between gap-3">
                          <div className="space-y-1.5">
                            <div className="flex items-center justify-between gap-2">
                              <Chip tone={STATUS_TONE[course.status] ?? 'neutral'}>
                                {course.status.replace(/_/g, ' ')}
                              </Chip>
                              <span className="font-mono text-[11px] text-ink-muted tabular-nums">
                                {course.total_duration_seconds > 0
                                  ? formatDuration(course.total_duration_seconds)
                                  : 'Duration pending'}
                              </span>
                            </div>
                            <h3 className="font-serif text-[18px] font-medium leading-snug text-ink group-hover:text-accent-text transition-colors line-clamp-2">
                              {course.title}
                            </h3>
                            {course.channel_title && (
                              <p className="text-[13px] text-ink-muted truncate">
                                {course.channel_title}
                              </p>
                            )}
                          </div>
                          <div className="flex items-center justify-between pt-2 border-t border-dashed border-border text-[13px]">
                            <span className="font-mono text-[11px] text-ink-muted tabular-nums">
                              {course.daily_target_minutes}m/day target
                            </span>
                            <span className="inline-flex items-center gap-1 font-medium text-ink group-hover:text-accent-text">
                              Open <ArrowRight className="h-3.5 w-3.5" strokeWidth={1.5} />
                            </span>
                          </div>
                        </div>
                      </Card>
                    </Link>
                  ))}
                </div>
              )}
            </section>
          </div>

          <aside className="lg:col-span-4 space-y-4">
            {streaksLoading ? (
              <Skeleton className="h-80 w-full" />
            ) : streaks ? (
              <StreakPanel summary={streaks} />
            ) : (
              <Card className="p-5">
                <p className="text-[14px] text-ink-muted">
                  Streak data will appear once you start watching lessons.
                </p>
              </Card>
            )}
          </aside>
        </div>
      </div>
    </AppShell>
  );
}

export default DashboardPage;
