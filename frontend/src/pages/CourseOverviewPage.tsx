import { useMemo, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { ArrowLeft, Play, Trash2 } from 'lucide-react';
import { AppShell } from '@/components/layout';
import { Button, Card, Chip, Dialog, Skeleton, Tabs } from '@/components/ui';
import { LectureTape, LoopProgressRing, type LectureTapeSegment } from '@/components/learn';
import { JobProgressStepper } from '@/features/course-new/JobProgressStepper';
import { TranscriptPanel } from '@/features/course-new/TranscriptPanel';
import { TopicEditor } from '@/features/course-editor/TopicEditor';
import { SchedulePlanner } from '@/features/schedule/SchedulePlanner';
import {
  extractApiErrorMessage,
  useCourseDetail,
  useCourseProgress,
  useCourseSchedule,
  useDeleteCourse,
  useJobProgress,
  usePasteTranscript,
  useRetryJob,
  useUploadTranscriptFile,
} from '@/hooks';
import { formatDuration, formatTimeRange } from '@/lib/time';
import { useUiStore } from '@/stores/uiStore';

type OverviewTab = 'outline' | 'editor' | 'schedule';

export function CourseOverviewPage() {
  const { courseId = '' } = useParams<{ courseId: string }>();
  const navigate = useNavigate();
  const pushToast = useUiStore((s) => s.pushToast);

  const [tab, setTab] = useState<OverviewTab>('outline');
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [transcriptError, setTranscriptError] = useState<string | null>(null);
  const [activeJobId, setActiveJobId] = useState<string | null>(null);

  const { data: course, isLoading, error } = useCourseDetail(courseId);
  const { data: schedule } = useCourseSchedule(courseId);
  const { data: progress } = useCourseProgress(courseId);
  const deleteCourse = useDeleteCourse();
  const pasteTranscript = usePasteTranscript(courseId);
  const uploadTranscript = useUploadTranscriptFile(courseId);
  const retryJob = useRetryJob();

  const latestJobId = activeJobId ?? course?.jobs?.[0]?.id ?? null;
  const liveJob = useJobProgress(latestJobId);

  const topics = useMemo(() => course?.topics ?? [], [course?.topics]);
  const tapeSegments = useMemo<LectureTapeSegment[]>(() => {
    const dayByTopic = new Map<string, number>();
    schedule?.days.forEach((d) => d.items.forEach((i) => dayByTopic.set(i.topic_id, d.day_number)));
    return topics.map((t, idx) => ({
      id: t.id,
      title: t.title,
      startSeconds: t.start_seconds,
      endSeconds: t.end_seconds,
      dayNumber: dayByTopic.get(t.id) ?? idx + 1,
      isCompleted: t.is_completed,
    }));
  }, [topics, schedule]);

  const firstLessonId = topics[0]?.lessons?.[0]?.id ?? null;

  const handleDelete = async () => {
    try {
      await deleteCourse.mutateAsync(courseId);
      pushToast({ title: 'Course deleted', tone: 'success' });
      navigate('/dashboard', { replace: true });
    } catch (err) {
      pushToast({ title: 'Could not delete course', description: extractApiErrorMessage(err), tone: 'danger' });
    }
  };

  if (isLoading) {
    return (
      <AppShell>
        <div className="space-y-4">
          <Skeleton className="h-8 w-48" />
          <Skeleton className="h-28 w-full" />
          <Skeleton className="h-64 w-full" />
        </div>
      </AppShell>
    );
  }

  if (error || !course) {
    return (
      <AppShell>
        <Card className="p-6 space-y-3">
          <h1 className="font-serif text-[24px] font-medium text-ink">Course not found</h1>
          <Link to="/dashboard">
            <Button variant="secondary">Back to dashboard</Button>
          </Link>
        </Card>
      </AppShell>
    );
  }

  return (
    <AppShell>
      <div className="space-y-5 lg:space-y-6 min-w-0">
        <div className="space-y-3 sm:space-y-4 border-b border-border pb-4 lg:pb-5 min-w-0">
          <Link
            to="/dashboard"
            className="inline-flex items-center gap-1.5 text-[13px] text-ink-muted hover:text-ink"
          >
            <ArrowLeft className="h-3.5 w-3.5" strokeWidth={1.5} /> Back to desk
          </Link>

          <div className="flex flex-col md:flex-row md:items-center justify-between gap-3 sm:gap-4 min-w-0">
            <div className="flex items-start gap-3 sm:gap-4 min-w-0">
              <div className="shrink-0">
                <LoopProgressRing
                  progress={(progress?.completion_pct ?? 0) / 100}
                  size={60}
                  showValue
                  label="Course completion"
                />
              </div>
              <div className="min-w-0 space-y-1">
                <div className="flex items-center gap-2 flex-wrap">
                  <Chip tone={course.status === 'ready' ? 'done' : 'accent'}>
                    {course.status.replace(/_/g, ' ')}
                  </Chip>
                  <span className="font-mono text-[12px] text-ink-muted tabular-nums">
                    {formatDuration(course.total_duration_seconds)}
                  </span>
                </div>
                <h1 className="font-serif text-[clamp(1.5rem,1.15rem+1.2vw,2.125rem)] font-medium leading-tight text-ink break-words">
                  {course.title}
                </h1>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2 shrink-0">
              {firstLessonId && (
                <Link to={`/courses/${course.id}/lessons/${firstLessonId}`}>
                  <Button variant="primary" leftIcon={<Play className="h-4 w-4" strokeWidth={1.5} />}>
                    Start learning
                  </Button>
                </Link>
              )}
              <Button
                variant="ghost"
                aria-label="Delete course"
                onClick={() => setConfirmDelete(true)}
                leftIcon={<Trash2 className="h-4 w-4 text-danger" strokeWidth={1.5} />}
              >
                Delete
              </Button>
            </div>
          </div>

          {tapeSegments.length > 0 && (
            <LectureTape
              segments={tapeSegments}
              totalDurationSeconds={course.total_duration_seconds || undefined}
              showDayLegend={Boolean(schedule)}
              onSegmentClick={(seg) => {
                const t = topics.find((item) => item.id === seg.id);
                const lessonId = t?.lessons?.[0]?.id;
                if (lessonId) navigate(`/courses/${course.id}/lessons/${lessonId}`);
              }}
            />
          )}
        </div>

        {liveJob && liveJob.status !== 'completed' && (
          <JobProgressStepper
            job={liveJob}
            isRetrying={retryJob.isPending}
            onRetry={() => retryJob.mutate(liveJob.id)}
            onOpenCourse={() => setActiveJobId(null)}
          />
        )}

        {course.status === 'needs_transcript' && !liveJob && (
          <TranscriptPanel
            isBusy={pasteTranscript.isPending || uploadTranscript.isPending}
            error={transcriptError}
            onPaste={async (content, format) => {
              setTranscriptError(null);
              try {
                const res = await pasteTranscript.mutateAsync({ content, format });
                setActiveJobId(res.job.id);
              } catch (err) {
                setTranscriptError(extractApiErrorMessage(err));
              }
            }}
            onUploadFile={async (file) => {
              setTranscriptError(null);
              try {
                const res = await uploadTranscript.mutateAsync({ file });
                setActiveJobId(res.job.id);
              } catch (err) {
                setTranscriptError(extractApiErrorMessage(err));
              }
            }}
          />
        )}

        <Tabs
          value={tab}
          onValueChange={setTab}
          items={[
            { value: 'outline', label: 'Outline', count: topics.length },
            { value: 'editor', label: 'Topic Editor' },
            { value: 'schedule', label: 'Schedule Planner', count: schedule?.total_days },
          ]}
        />

        {tab === 'outline' && (
          <div className="space-y-3">
            {topics.length === 0 ? (
              <Card className="p-6 text-[14px] text-ink-muted">
                No topics yet. Attach a transcript above or add topics manually in Topic Editor.
              </Card>
            ) : (
              topics.map((topic, idx) => (
                <Card key={topic.id} className="p-4 space-y-2 min-w-0">
                  <div className="flex items-start justify-between gap-3 min-w-0">
                    <div className="min-w-0">
                      <p className="font-mono text-[11px] uppercase tracking-[0.06em] text-ink-muted tabular-nums break-words">
                        Topic {String(idx + 1).padStart(2, '0')} · {formatTimeRange(topic.start_seconds, topic.end_seconds)}
                      </p>
                      <h3 className="font-serif text-[19px] font-medium text-ink break-words">{topic.title}</h3>
                      {topic.summary && <p className="text-[14px] text-ink-muted mt-1 break-words">{topic.summary}</p>}
                    </div>
                    {topic.is_completed && <Chip tone="done" className="shrink-0">Done</Chip>}
                  </div>
                  {topic.lessons.length > 0 && (
                    <div className="flex flex-wrap gap-2 pt-2 border-t border-dashed border-border">
                      {topic.lessons.map((lesson) => (
                        <Link key={lesson.id} to={`/courses/${course.id}/lessons/${lesson.id}`}>
                          <Button size="sm" variant="secondary">
                            {lesson.part_label ?? lesson.title}
                          </Button>
                        </Link>
                      ))}
                    </div>
                  )}
                </Card>
              ))
            )}
          </div>
        )}

        {tab === 'editor' && <TopicEditor courseId={course.id} topics={topics} />}

        {tab === 'schedule' && (
          <SchedulePlanner
            courseId={course.id}
            schedule={schedule}
            defaultTargetMinutes={course.daily_target_minutes}
            hasTopics={topics.length > 0}
          />
        )}
      </div>

      <Dialog
        open={confirmDelete}
        onOpenChange={setConfirmDelete}
        title="Delete course?"
        description="This permanently removes the course, its topics, schedule, notes, and quiz history."
        footer={
          <>
            <Button variant="ghost" onClick={() => setConfirmDelete(false)}>Cancel</Button>
            <Button variant="danger" loading={deleteCourse.isPending} onClick={handleDelete}>
              Delete course
            </Button>
          </>
        }
      >
        <p className="text-[14px] text-ink-muted">Course: <strong className="text-ink">{course.title}</strong></p>
      </Dialog>
    </AppShell>
  );
}

export default CourseOverviewPage;
