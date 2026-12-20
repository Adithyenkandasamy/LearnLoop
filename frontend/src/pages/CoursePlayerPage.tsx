import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import {
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Keyboard,
  PanelLeft,
  PanelRight,
  X,
} from 'lucide-react';
import { AppShell } from '@/components/layout';
import { Button, Card, Dialog, Skeleton, Tabs } from '@/components/ui';
import { GoalCelebration } from '@/components/learn';
import { AssistantPanel } from '@/features/assistant/AssistantPanel';
import { NotesPanel } from '@/features/player/NotesPanel';
import { ScheduleSidebar } from '@/features/player/ScheduleSidebar';
import { ShortcutsDialog } from '@/features/player/ShortcutsDialog';
import { QuizPanel } from '@/features/quiz/QuizPanel';
import {
  detectBrowserTimezone,
  useCompleteLesson,
  useCourseDetail,
  useCourseSchedule,
  useCurrentUser,
  useLessonDetail,
  useSendHeartbeat,
  useYouTubePlayer,
} from '@/hooks';
import { formatTimeRange } from '@/lib/time';
import { useUiStore } from '@/stores/uiStore';
import { cn } from '@/lib/cn';

type RightTab = 'ai' | 'concepts' | 'timestamps' | 'mine' | 'quiz' | 'assistant';

export function CoursePlayerPage() {
  const { courseId = '', lessonId = '' } = useParams<{ courseId: string; lessonId: string }>();
  const navigate = useNavigate();
  const pushToast = useUiStore((s) => s.pushToast);

  const [leftOpen, setLeftOpen] = useState(true);
  const [rightOpen, setRightOpen] = useState(true);
  const [rightTab, setRightTab] = useState<RightTab>('ai');
  const [focusNewNote, setFocusNewNote] = useState(0);
  const [shortcutsOpen, setShortcutsOpen] = useState(false);
  const [lessonEnded, setLessonEnded] = useState(false);
  const [celebrationStreak, setCelebrationStreak] = useState<number | null>(null);

  const { data: user } = useCurrentUser();
  const { data: course } = useCourseDetail(courseId);
  const { data: schedule } = useCourseSchedule(courseId);
  const { data: lesson, isLoading } = useLessonDetail(lessonId);
  const completeLesson = useCompleteLesson(courseId);
  const sendHeartbeat = useSendHeartbeat(courseId);

  const sessionIdRef = useRef(`sess-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`);
  const seqRef = useRef(0);
  const lastSampleRef = useRef<{ time: number; wallMs: number } | null>(null);
  const goalCelebratedRef = useRef(false);

  const orderedLessons = useMemo(
    () => (course?.topics ?? []).flatMap((t) => t.lessons),
    [course?.topics],
  );
  const currentIdx = orderedLessons.findIndex((l) => l.id === lessonId);
  const prevLesson = currentIdx > 0 ? orderedLessons[currentIdx - 1] : null;
  const nextLesson = currentIdx >= 0 && currentIdx < orderedLessons.length - 1 ? orderedLessons[currentIdx + 1] : null;

  const youtubeVideoId = useMemo(() => {
    const match = course?.videos?.find((cv) => cv.video_id === lesson?.video_id);
    return match?.video?.youtube_video_id ?? '';
  }, [course?.videos, lesson?.video_id]);

  const handleTick = useCallback(
    (state: {
      currentTime: number;
      playbackRate: number;
      isPlaying: boolean;
      isMuted: boolean;
      isVisible: boolean;
    }) => {
      if (!lesson) return;
      const eligible = state.isPlaying && state.isVisible && !state.isMuted;
      if (!eligible) {
        lastSampleRef.current = null;
        return;
      }
      const nowMs = Date.now();
      const prev = lastSampleRef.current;
      if (!prev) {
        lastSampleRef.current = { time: state.currentTime, wallMs: nowMs };
        return;
      }
      const wallSeconds = (nowMs - prev.wallMs) / 1000;
      const delta = state.currentTime - prev.time;
      if (wallSeconds >= 10 && delta > 0.5) {
        lastSampleRef.current = { time: state.currentTime, wallMs: nowMs };
        seqRef.current += 1;
        sendHeartbeat.mutate(
          {
            video_id: lesson.video_id,
            lesson_id: lesson.id,
            session_id: sessionIdRef.current,
            sequence_num: seqRef.current,
            start_seconds: Math.max(0, prev.time),
            end_seconds: state.currentTime,
            playback_rate: state.playbackRate,
            wall_clock_seconds: wallSeconds,
            event_timezone: user?.preferences?.timezone ?? detectBrowserTimezone(),
          },
          {
            onSuccess: (res) => {
              if (res.goal_met_today && !goalCelebratedRef.current) {
                goalCelebratedRef.current = true;
                setCelebrationStreak(res.current_streak ?? 1);
              }
            },
          },
        );
      }
    },
    [lesson, sendHeartbeat, user?.preferences?.timezone],
  );

  const player = useYouTubePlayer({
    videoId: youtubeVideoId,
    startSeconds: lesson?.start_seconds ?? 0,
    endSeconds: lesson?.end_seconds ?? 0,
    onLessonEnd: () => setLessonEnded(true),
    onTick: handleTick,
  });

  useEffect(() => {
    setLessonEnded(false);
    lastSampleRef.current = null;
  }, [lessonId]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const target = e.target as HTMLElement | null;
      if (target && ['INPUT', 'TEXTAREA', 'SELECT'].includes(target.tagName)) return;
      const key = e.key.toLowerCase();
      if (key === 'f') {
        setLeftOpen((v) => !v);
        setRightOpen((v) => !v);
      } else if (key === 'j' && prevLesson) {
        navigate(`/courses/${courseId}/lessons/${prevLesson.id}`);
      } else if (key === 'k' && nextLesson) {
        navigate(`/courses/${courseId}/lessons/${nextLesson.id}`);
      } else if (key === 'n') {
        setRightOpen(true);
        setRightTab('mine');
        setFocusNewNote((c) => c + 1);
      } else if (e.key === '?') {
        setShortcutsOpen(true);
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [courseId, prevLesson, nextLesson, navigate]);

  const handleComplete = async () => {
    if (!lesson) return;
    await completeLesson.mutateAsync(lesson.id);
    pushToast({ title: 'Lesson marked complete', tone: 'success' });
  };

  if (isLoading || !lesson) {
    return (
      <AppShell fullWidth hideBottomBar>
        <div className="p-6 space-y-4">
          <Skeleton className="h-8 w-64" />
          <Skeleton className="aspect-video max-w-4xl w-full" />
        </div>
      </AppShell>
    );
  }

  return (
    <AppShell fullWidth hideBottomBar>
      <div className="flex flex-col lg:flex-row min-h-[calc(100vh-3.5rem)]">
        {leftOpen && (
          <aside className="lg:w-[300px] shrink-0 border-b lg:border-b-0 lg:border-r border-border bg-surface p-4 overflow-y-auto max-h-[320px] lg:max-h-[calc(100vh-3.5rem)]">
            <div className="flex items-center justify-between mb-3 pb-2 border-b border-border">
              <Link to={`/courses/${courseId}`} className="text-[13px] font-medium text-ink hover:text-accent-text truncate">
                {course?.title ?? 'Course'}
              </Link>
              <button
                type="button"
                aria-label="Hide schedule"
                onClick={() => setLeftOpen(false)}
                className="rounded-sm p-1 text-ink-muted hover:text-ink"
              >
                <X className="h-4 w-4" strokeWidth={1.5} />
              </button>
            </div>
            <ScheduleSidebar
              courseId={courseId}
              activeLessonId={lesson.id}
              schedule={schedule}
              topics={course?.topics ?? []}
            />
          </aside>
        )}

        <div className="flex-1 min-w-0 p-4 sm:p-6 space-y-5 overflow-y-auto">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              {!leftOpen && (
                <Button size="sm" variant="secondary" onClick={() => setLeftOpen(true)} leftIcon={<PanelLeft className="h-4 w-4" strokeWidth={1.5} />}>
                  Schedule
                </Button>
              )}
              <span className="font-mono text-[12px] text-ink-muted tabular-nums">
                {formatTimeRange(lesson.start_seconds, lesson.end_seconds)}
              </span>
            </div>
            <div className="flex items-center gap-2">
              <Button size="sm" variant="ghost" aria-label="Keyboard shortcuts" onClick={() => setShortcutsOpen(true)}>
                <Keyboard className="h-4 w-4" strokeWidth={1.5} />
              </Button>
              {!rightOpen && (
                <Button size="sm" variant="secondary" onClick={() => setRightOpen(true)} leftIcon={<PanelRight className="h-4 w-4" strokeWidth={1.5} />}>
                  Study panel
                </Button>
              )}
            </div>
          </div>

          <div className="overflow-hidden rounded-md border border-ink/25 bg-[#12110E] aspect-video relative">
            {youtubeVideoId ? (
              <div ref={player.containerRef} className="h-full w-full" />
            ) : (
              <div className="flex h-full items-center justify-center p-6 text-center text-[14px] text-[#ECE7D9]">
                Video embed unavailable for this lesson.
              </div>
            )}
            {(player.loadError || player.errorCode) && (
              <div className="absolute inset-0 flex items-center justify-center bg-[#12110E]/90 p-6 text-center text-[14px] text-[#ECE7D9]">
                {player.loadError ?? `YouTube player reported error code ${player.errorCode}.`}
              </div>
            )}
          </div>

          {lessonEnded && (
            <Card className="p-4 border-done bg-[var(--done-wash)] flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div>
                <p className="font-serif text-[18px] font-medium text-ink">Lesson segment complete</p>
                <p className="text-[13px] text-ink-muted">Mark complete or jump right to the next lesson.</p>
              </div>
              <div className="flex items-center gap-2">
                {!lesson.is_completed && (
                  <Button size="sm" variant="primary" onClick={handleComplete}>
                    Mark completed
                  </Button>
                )}
                {nextLesson && (
                  <Button size="sm" variant="secondary" onClick={() => navigate(`/courses/${courseId}/lessons/${nextLesson.id}`)}>
                    Next lesson
                  </Button>
                )}
              </div>
            </Card>
          )}

          <div className="space-y-2 border-b border-border pb-4">
            <h1 className="font-serif text-[26px] sm:text-[30px] font-medium leading-tight text-ink">
              {lesson.title}
            </h1>
            {lesson.topic_summary && <p className="text-[15px] text-ink-muted">{lesson.topic_summary}</p>}
          </div>

          {lesson.learning_objectives.length > 0 && (
            <Card variant="subtle" className="p-4 space-y-2">
              <p className="font-mono text-[11px] uppercase tracking-[0.08em] text-ink-muted">
                Objectives
              </p>
              <ul className="list-disc pl-5 space-y-1 text-[14px] text-ink">
                {lesson.learning_objectives.map((obj) => (
                  <li key={obj}>{obj}</li>
                ))}
              </ul>
            </Card>
          )}

          <div className="flex flex-wrap items-center justify-between gap-3 pt-2">
            <div className="flex items-center gap-2">
              <Button
                variant="secondary"
                size="sm"
                disabled={!prevLesson}
                leftIcon={<ChevronLeft className="h-4 w-4" strokeWidth={1.5} />}
                onClick={() => prevLesson && navigate(`/courses/${courseId}/lessons/${prevLesson.id}`)}
              >
                Previous
              </Button>
              <Button
                variant="secondary"
                size="sm"
                disabled={!nextLesson}
                rightIcon={<ChevronRight className="h-4 w-4" strokeWidth={1.5} />}
                onClick={() => nextLesson && navigate(`/courses/${courseId}/lessons/${nextLesson.id}`)}
              >
                Next
              </Button>
            </div>

            <Button
              variant={lesson.is_completed ? 'secondary' : 'primary'}
              size="sm"
              loading={completeLesson.isPending}
              disabled={lesson.is_completed}
              leftIcon={<CheckCircle2 className={cn('h-4 w-4', lesson.is_completed && 'text-done')} strokeWidth={1.75} />}
              onClick={handleComplete}
            >
              {lesson.is_completed ? 'Completed' : 'Mark as completed'}
            </Button>
          </div>
        </div>

        {rightOpen && (
          <aside className="lg:w-[340px] shrink-0 border-t lg:border-t-0 lg:border-l border-border bg-surface p-4 flex flex-col gap-3 max-h-[540px] lg:max-h-[calc(100vh-3.5rem)] overflow-y-auto">
            <div className="flex items-center justify-between gap-2">
              <span className="font-mono text-[11px] uppercase tracking-[0.08em] text-ink-muted">
                Study companion
              </span>
              <button
                type="button"
                aria-label="Hide study panel"
                onClick={() => setRightOpen(false)}
                className="rounded-sm p-1 text-ink-muted hover:text-ink"
              >
                <X className="h-4 w-4" strokeWidth={1.5} />
              </button>
            </div>

            <Tabs
              value={rightTab}
              onValueChange={setRightTab}
              items={[
                { value: 'ai', label: 'AI Notes' },
                { value: 'concepts', label: 'Concepts' },
                { value: 'timestamps', label: 'Times' },
                { value: 'mine', label: 'My Notes' },
                { value: 'quiz', label: 'Quiz' },
                { value: 'assistant', label: 'Assistant' },
              ]}
            />

            <div className="flex-1 min-h-0">
              {rightTab === 'quiz' ? (
                <QuizPanel lessonId={lesson.id} onSeek={player.seekTo} />
              ) : rightTab === 'assistant' ? (
                <AssistantPanel lessonId={lesson.id} onSeek={player.seekTo} />
              ) : (
                <NotesPanel
                  courseId={courseId}
                  lesson={lesson}
                  currentTime={player.currentTime}
                  mode={rightTab}
                  onSeek={player.seekTo}
                  focusNewNote={focusNewNote}
                />
              )}
            </div>
          </aside>
        )}
      </div>

      <ShortcutsDialog open={shortcutsOpen} onOpenChange={setShortcutsOpen} />

      <Dialog
        open={celebrationStreak !== null}
        onOpenChange={(open) => !open && setCelebrationStreak(null)}
        title="Goal reached"
        size="sm"
        footer={<Button variant="primary" onClick={() => setCelebrationStreak(null)}>Keep going</Button>}
      >
        <GoalCelebration
          streakDays={celebrationStreak ?? 1}
          title="Daily loop closed"
          subtitle="You hit today's study target with verified watch time."
        />
      </Dialog>
    </AppShell>
  );
}

export default CoursePlayerPage;
