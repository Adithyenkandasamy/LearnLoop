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

  const [isXl, setIsXl] = useState<boolean>(() =>
    typeof window !== 'undefined' && typeof window.matchMedia === 'function'
      ? window.matchMedia('(min-width: 1280px)').matches
      : true,
  );
  const [leftOpen, setLeftOpen] = useState(true);
  const [drawerOpen, setDrawerOpen] = useState(false);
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
    if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') return;
    const mq = window.matchMedia('(min-width: 1280px)');
    const onChange = (e: MediaQueryListEvent) => {
      setIsXl(e.matches);
      if (e.matches) {
        setDrawerOpen(false);
      }
    };
    setIsXl(mq.matches);
    mq.addEventListener('change', onChange);
    return () => mq.removeEventListener('change', onChange);
  }, []);

  useEffect(() => {
    if (!drawerOpen) return;
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    const onEsc = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        setDrawerOpen(false);
      }
    };
    window.addEventListener('keydown', onEsc);
    return () => {
      document.body.style.overflow = prevOverflow;
      window.removeEventListener('keydown', onEsc);
    };
  }, [drawerOpen]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const target = e.target as HTMLElement | null;
      if (target && ['INPUT', 'TEXTAREA', 'SELECT'].includes(target.tagName)) return;
      const key = e.key.toLowerCase();
      if (key === 'f') {
        if (isXl) {
          setLeftOpen((v) => !v);
        } else {
          setDrawerOpen(false);
        }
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
  }, [courseId, isXl, prevLesson, nextLesson, navigate]);

  const handleComplete = async () => {
    if (!lesson) return;
    await completeLesson.mutateAsync(lesson.id);
    pushToast({ title: 'Lesson marked complete', tone: 'success' });
  };

  if (isLoading || !lesson) {
    return (
      <AppShell fullWidth hideBottomBar>
        <div className="mx-auto w-full max-w-[1600px] px-4 py-5 sm:px-6 space-y-4">
          <Skeleton className="h-7 w-56 max-w-full" />
          <Skeleton className="aspect-video w-full max-w-[min(100%,calc(56dvh*16/9))]" />
        </div>
      </AppShell>
    );
  }

  return (
    <AppShell fullWidth hideBottomBar>
      <div className="mx-auto flex w-full max-w-[1600px] flex-col lg:h-[calc(100dvh-3.5rem)] lg:flex-row lg:overflow-hidden 2xl:border-x 2xl:border-border">
        {leftOpen && (
          <aside className="hidden xl:flex xl:flex-col xl:w-[clamp(228px,18vw,280px)] xl:shrink-0 border-r border-border bg-surface min-h-0">
            <div className="flex items-center justify-between gap-2 px-4 pt-3.5 pb-2.5 border-b border-border shrink-0">
              <Link
                to={`/courses/${courseId}`}
                className="min-w-0 text-[13px] font-medium text-ink hover:text-accent-text truncate"
              >
                {course?.title ?? 'Course'}
              </Link>
              <button
                type="button"
                aria-label="Hide schedule"
                onClick={() => setLeftOpen(false)}
                className="shrink-0 rounded-sm p-1 text-ink-muted hover:text-ink hover:bg-surface-2"
              >
                <X className="h-4 w-4" strokeWidth={1.5} />
              </button>
            </div>
            <div className="flex-1 min-h-0 overflow-y-auto overscroll-contain p-3.5">
              <ScheduleSidebar
                courseId={courseId}
                activeLessonId={lesson.id}
                schedule={schedule}
                topics={course?.topics ?? []}
              />
            </div>
          </aside>
        )}

        {drawerOpen && (
          <div
            className="fixed inset-0 z-40 xl:hidden"
            role="dialog"
            aria-modal="true"
            aria-label="Course schedule"
          >
            <div
              className="fixed inset-0 bg-[#12110E]/55 transition-opacity"
              onClick={() => setDrawerOpen(false)}
              aria-hidden="true"
            />
            <aside className="fixed inset-y-0 left-0 z-50 flex w-[min(88vw,320px)] max-w-full flex-col border-r border-border bg-surface shadow-stamp">
              <div className="flex items-center justify-between gap-2 px-4 pt-4 pb-3 border-b border-border shrink-0">
                <Link
                  to={`/courses/${courseId}`}
                  onClick={() => setDrawerOpen(false)}
                  className="min-w-0 text-[13px] font-medium text-ink hover:text-accent-text truncate"
                >
                  {course?.title ?? 'Course'}
                </Link>
                <button
                  type="button"
                  aria-label="Hide schedule"
                  onClick={() => setDrawerOpen(false)}
                  className="shrink-0 rounded-sm p-1.5 text-ink-muted hover:text-ink hover:bg-surface-2"
                >
                  <X className="h-4 w-4" strokeWidth={1.5} />
                </button>
              </div>
              <div className="flex-1 min-h-0 overflow-y-auto overscroll-contain p-3.5">
                <ScheduleSidebar
                  courseId={courseId}
                  activeLessonId={lesson.id}
                  schedule={schedule}
                  topics={course?.topics ?? []}
                  onNavigate={() => setDrawerOpen(false)}
                />
              </div>
            </aside>
          </div>
        )}

        <div className="flex-1 min-w-0 min-h-0 lg:overflow-y-auto overscroll-contain">
          <div className="mx-auto w-full max-w-[min(100%,1120px)] px-3 py-3 sm:px-5 sm:py-4 lg:px-5 lg:py-3.5 xl:px-6 xl:py-4 2xl:px-8 2xl:py-5 space-y-3 sm:space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2 min-w-0">
              <div className="flex items-center gap-2 min-w-0">
                <Button
                  size="sm"
                  variant="secondary"
                  onClick={() => {
                    if (isXl) {
                      setLeftOpen(true);
                    } else {
                      setDrawerOpen(true);
                    }
                  }}
                  className={cn(leftOpen && 'xl:hidden')}
                  leftIcon={<PanelLeft className="h-4 w-4" strokeWidth={1.5} />}
                >
                  Schedule
                </Button>
                <span className="font-mono text-[11px] sm:text-[12px] text-ink-muted tabular-nums whitespace-nowrap">
                  {formatTimeRange(lesson.start_seconds, lesson.end_seconds)}
                </span>
              </div>
              <div className="flex items-center gap-1.5 sm:gap-2 shrink-0">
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

            <div className="mx-auto w-full max-w-[min(100%,calc(68dvh*16/9))] lg:max-w-[min(100%,calc(54dvh*16/9))] xl:max-w-[min(100%,calc(52dvh*16/9))] 2xl:max-w-[min(100%,calc(58dvh*16/9))]">
              <div className="relative aspect-video w-full max-w-full overflow-hidden rounded-md border border-ink/25 bg-[#12110E]">
                {youtubeVideoId ? (
                  <div ref={player.containerRef} className="h-full w-full" />
                ) : (
                  <div className="flex h-full items-center justify-center p-4 sm:p-6 text-center text-[13px] sm:text-[14px] text-[#ECE7D9]">
                    Video embed unavailable for this lesson.
                  </div>
                )}
                {(player.loadError || player.errorCode) && (
                  <div className="absolute inset-0 flex items-center justify-center bg-[#12110E]/90 p-4 sm:p-6 text-center text-[13px] sm:text-[14px] text-[#ECE7D9]">
                    {player.loadError ?? `YouTube player reported error code ${player.errorCode}.`}
                  </div>
                )}
              </div>
            </div>

            {lessonEnded && (
              <Card className="p-3.5 sm:p-4 border-done bg-[var(--done-wash)] flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                <div className="min-w-0">
                  <p className="font-serif text-[17px] sm:text-[18px] font-medium text-ink">Lesson segment complete</p>
                  <p className="text-[13px] text-ink-muted">Mark complete or jump right to the next lesson.</p>
                </div>
                <div className="flex flex-wrap items-center gap-2 shrink-0">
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

            <div className="space-y-2.5 border-b border-border pb-3 sm:pb-3.5 min-w-0">
              <div className="space-y-1 min-w-0">
                <h1 className="font-serif text-[clamp(1.25rem,1.2vw+0.85rem,1.875rem)] font-medium leading-tight text-ink break-words [overflow-wrap:anywhere]">
                  {lesson.title}
                </h1>
                {lesson.topic_summary && (
                  <p className="text-[13px] sm:text-[14px] lg:text-[15px] leading-snug text-ink-muted break-words [overflow-wrap:anywhere]">
                    {lesson.topic_summary}
                  </p>
                )}
              </div>

              <div className="flex flex-wrap items-center justify-between gap-2 pt-0.5">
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

            {lesson.learning_objectives.length > 0 && (
              <Card variant="subtle" className="p-3.5 sm:p-4 space-y-2 min-w-0">
                <p className="font-mono text-[11px] uppercase tracking-[0.08em] text-ink-muted">
                  Objectives
                </p>
                <ul className="list-disc pl-5 space-y-1 text-[13px] sm:text-[14px] text-ink break-words [overflow-wrap:anywhere]">
                  {lesson.learning_objectives.map((obj) => (
                    <li key={obj}>{obj}</li>
                  ))}
                </ul>
              </Card>
            )}
          </div>
        </div>

        {rightOpen && (
          <aside className="flex w-full min-w-0 flex-col border-t border-border bg-surface lg:w-[clamp(296px,24.5vw,400px)] lg:shrink-0 lg:border-t-0 lg:border-l lg:min-h-0">
            <div className="flex items-center justify-between gap-2 px-3.5 pt-3.5 pb-2 sm:px-4 shrink-0">
              <span className="font-mono text-[11px] uppercase tracking-[0.08em] text-ink-muted">
                Study companion
              </span>
              <button
                type="button"
                aria-label="Hide study panel"
                onClick={() => setRightOpen(false)}
                className="shrink-0 rounded-sm p-1 text-ink-muted hover:text-ink hover:bg-surface-2"
              >
                <X className="h-4 w-4" strokeWidth={1.5} />
              </button>
            </div>

            <div className="px-3.5 sm:px-4 shrink-0 min-w-0">
              <Tabs
                value={rightTab}
                onValueChange={setRightTab}
                className="max-w-full"
                items={[
                  { value: 'ai', label: 'AI Notes' },
                  { value: 'concepts', label: 'Concepts' },
                  { value: 'timestamps', label: 'Times' },
                  { value: 'mine', label: 'My Notes' },
                  { value: 'quiz', label: 'Quiz' },
                  { value: 'assistant', label: 'Assistant' },
                ]}
              />
            </div>

            <div
              className={cn(
                'flex-1 min-h-0 min-w-0 px-3.5 py-3 sm:px-4 sm:py-3.5',
                rightTab === 'assistant'
                  ? 'flex flex-col lg:overflow-hidden'
                  : 'lg:overflow-y-auto overscroll-contain',
              )}
            >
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
