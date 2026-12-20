import { Link } from 'react-router-dom';
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { AppShell } from '@/components/layout';
import { Button, Card, Skeleton } from '@/components/ui';
import { formatShortDate, useAnalytics } from '@/hooks';
import { formatDuration } from '@/lib/time';

export function AnalyticsPage() {
  const { data, isLoading, error } = useAnalytics(30);

  if (isLoading) {
    return (
      <AppShell>
        <div className="space-y-4">
          <Skeleton className="h-10 w-52" />
          <div className="grid grid-cols-2 lg:grid-cols-5 gap-3">
            {Array.from({ length: 5 }).map((_, i) => (
              <Skeleton key={i} className="h-24 w-full" />
            ))}
          </div>
          <Skeleton className="h-72 w-full" />
        </div>
      </AppShell>
    );
  }

  if (error || !data) {
    return (
      <AppShell>
        <Card className="p-6">
          <p className="text-[14px] text-danger">Unable to load analytics right now.</p>
        </Card>
      </AppShell>
    );
  }

  const metrics = [
    { label: 'Total hours', value: `${data.total_hours}h` },
    { label: 'Courses', value: String(data.total_courses) },
    { label: 'Lessons done', value: String(data.total_lessons_completed) },
    { label: 'Topics mastered', value: String(data.topics_mastered) },
    { label: 'Avg daily', value: `${Math.round(data.avg_daily_study_minutes)}m` },
  ];

  const hasActivity = data.total_unique_watched_minutes > 0 || data.total_lessons_completed > 0;
  const chartData = data.daily_trend.map((p) => ({
    date: formatShortDate(p.local_date),
    minutes: Math.round(p.watched_minutes),
  }));

  return (
    <AppShell>
      <div className="space-y-6">
        <header className="space-y-1 border-b border-border pb-4">
          <p className="font-mono text-[11px] uppercase tracking-[0.08em] text-ink-muted">
            Last 30 days
          </p>
          <h1 className="font-serif text-[32px] font-medium leading-tight text-ink">
            Learning analytics
          </h1>
        </header>

        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3">
          {metrics.map((m) => (
            <Card key={m.label} variant="index" className="p-4 space-y-1">
              <p className="font-mono text-[11px] uppercase tracking-[0.06em] text-ink-muted">
                {m.label}
              </p>
              <p className="font-serif text-[28px] font-medium leading-none tabular-nums text-ink">
                {m.value}
              </p>
            </Card>
          ))}
        </div>

        {!hasActivity ? (
          <Card variant="surface" className="p-8 text-center space-y-3">
            <h2 className="font-serif text-[22px] font-medium text-ink">No study data yet</h2>
            <p className="text-[14px] text-ink-muted max-w-md mx-auto">
              Metrics populate strictly from verified watch time, completed lessons, and graded
              quizzes. Start a course to see your study rhythm here.
            </p>
            <Link to="/courses/new" className="inline-block">
              <Button variant="primary">Import a lecture</Button>
            </Link>
          </Card>
        ) : (
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
            <Card className="lg:col-span-7 p-5 space-y-3">
              <h2 className="font-serif text-[20px] font-medium text-ink">Daily study minutes</h2>
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={chartData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" vertical={false} />
                    <XAxis dataKey="date" tick={{ fill: 'var(--ink-muted)', fontSize: 11 }} />
                    <YAxis tick={{ fill: 'var(--ink-muted)', fontSize: 11 }} />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: 'var(--surface)',
                        borderColor: 'var(--border)',
                        borderRadius: '6px',
                        color: 'var(--ink)',
                      }}
                    />
                    <Bar dataKey="minutes" fill="var(--accent)" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Card>

            <Card className="lg:col-span-5 p-5 space-y-3">
              <h2 className="font-serif text-[20px] font-medium text-ink">Course progress</h2>
              <ul className="space-y-3">
                {data.courses.map((c) => (
                  <li key={c.course_id} className="space-y-1.5">
                    <div className="flex items-center justify-between gap-2 text-[14px]">
                      <Link to={`/courses/${c.course_id}`} className="truncate font-medium text-ink hover:text-accent-text">
                        {c.title}
                      </Link>
                      <span className="font-mono text-[12px] text-ink-muted tabular-nums shrink-0">
                        {Math.round(c.completion_pct)}%
                      </span>
                    </div>
                    <div className="h-2 w-full overflow-hidden rounded-full bg-surface-2 border border-border">
                      <div
                        className="h-full bg-done"
                        style={{ width: `${Math.min(100, Math.max(0, c.completion_pct))}%` }}
                      />
                    </div>
                    <p className="font-mono text-[11px] text-ink-muted tabular-nums">
                      {c.lessons_completed}/{c.lessons_total} lessons · {formatDuration(c.watched_seconds)} watched
                    </p>
                  </li>
                ))}
              </ul>
            </Card>
          </div>
        )}

        {data.quiz_performance_by_topic.length > 0 && (
          <Card className="p-5 space-y-3">
            <h2 className="font-serif text-[20px] font-medium text-ink">
              Quiz performance by topic
            </h2>
            <p className="font-mono text-[11px] text-ink-muted">
              A topic counts as mastered once completed and scored 70% or higher on its quiz.
            </p>
            <div className="h-60 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.quiz_performance_by_topic.slice(0, 10)}>
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" vertical={false} />
                  <XAxis dataKey="topic_title" tick={{ fill: 'var(--ink-muted)', fontSize: 11 }} />
                  <YAxis domain={[0, 100]} tick={{ fill: 'var(--ink-muted)', fontSize: 11 }} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: 'var(--surface)',
                      borderColor: 'var(--border)',
                      borderRadius: '6px',
                      color: 'var(--ink)',
                    }}
                  />
                  <Bar dataKey="best_score_pct" fill="var(--done)" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </Card>
        )}
      </div>
    </AppShell>
  );
}

export default AnalyticsPage;
