import { useState, type FormEvent } from 'react';
import { useNavigate } from 'react-router-dom';
import { ArrowRight, Link2 } from 'lucide-react';
import { DayCard, LectureTape, LoopProgressRing, StreakHeatmap } from '@/components/learn';
import { Button, Chip, FlameIcon, Input } from '@/components/ui';
import { parseYouTubeUrl } from '@/lib/urlParser';
import {
  SAMPLE_COMPACT_HEATMAP,
  SAMPLE_COURSE_LABEL,
  SAMPLE_COURSE_META,
  SAMPLE_DAYS,
  SAMPLE_TAPE_SEGMENTS,
} from './sampleCourse';

export function HeroSection() {
  const navigate = useNavigate();
  const [urlInput, setUrlInput] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [selectedSegId, setSelectedSegId] = useState<string>('t3');

  const todayDay = SAMPLE_DAYS[1];

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const trimmed = urlInput.trim();
    if (!trimmed) {
      setError('Paste a YouTube video or playlist link to get started.');
      return;
    }
    const parsed = parseYouTubeUrl(trimmed);
    if (!parsed) {
      setError('Enter a valid YouTube URL (youtube.com/watch, youtu.be, shorts, or playlist).');
      return;
    }
    setError(null);
    navigate(`/signup?url=${encodeURIComponent(parsed.normalizedUrl)}`);
  }

  function handleExploreClick() {
    document.getElementById('how-it-works')?.scrollIntoView({ behavior: 'smooth' });
  }

  return (
    <section className="paper-grain relative overflow-x-clip border-b border-border">
      <div className="mx-auto w-full max-w-[1440px] 2xl:max-w-[1600px] px-4 sm:px-6 lg:px-8 xl:px-12 py-[clamp(2rem,5vh,4.5rem)] lg:py-[clamp(2.5rem,6vh,5.5rem)]">
        <div className="grid items-center gap-8 sm:gap-10 lg:grid-cols-12 lg:gap-10 xl:gap-14">
          {/* Left editorial column */}
          <div className="min-w-0 lg:col-span-6 flex flex-col gap-5 sm:gap-6">
            <h1 className="font-serif text-[clamp(1.95rem,3.2vw+0.9rem,3.65rem)] font-medium leading-[1.08] tracking-[-0.025em] text-ink">
              Turn any YouTube lecture into a learning journey you{' '}
              <span className="relative inline-block whitespace-nowrap">
                actually finish
                <svg
                  viewBox="0 0 260 16"
                  fill="none"
                  xmlns="http://www.w3.org/2000/svg"
                  aria-hidden="true"
                  className="pointer-events-none absolute -bottom-1 left-0 w-full h-[12px]"
                  preserveAspectRatio="none"
                >
                  <path
                    d="M2 11.5C58 5.2 146 3.5 258 9.2"
                    stroke="var(--accent)"
                    strokeWidth="3.2"
                    strokeLinecap="round"
                  />
                  <path
                    d="M18 13.8C92 10.6 178 9.5 244 12.1"
                    stroke="var(--accent)"
                    strokeWidth="1.4"
                    strokeLinecap="round"
                    opacity="0.55"
                  />
                </svg>
              </span>
              .
            </h1>

            <p className="max-w-[60ch] text-[clamp(0.975rem,0.35vw+0.88rem,1.125rem)] leading-[1.6] text-ink-muted">
              Paste a YouTube video, choose your daily study time, and let AI transform hours of
              content into structured lessons.
            </p>

            <form onSubmit={handleSubmit} noValidate className="flex flex-col gap-3 pt-1 max-w-[60ch]">
              <div className="flex flex-col sm:flex-row gap-2.5">
                <Input
                  type="url"
                  value={urlInput}
                  onChange={(e) => {
                    setUrlInput(e.target.value);
                    if (error) setError(null);
                  }}
                  placeholder="https://www.youtube.com/watch?v=..."
                  aria-label="YouTube video or playlist URL"
                  leftAdornment={<Link2 className="h-4 w-4" strokeWidth={1.5} />}
                  error={error ?? undefined}
                  containerClassName="min-w-0 flex-1"
                />
                <Button
                  type="submit"
                  variant="primary"
                  size="md"
                  rightIcon={<ArrowRight className="h-4 w-4" strokeWidth={1.75} />}
                  className="w-full sm:w-auto sm:shrink-0 h-10"
                >
                  Start learning
                </Button>
              </div>

              <div className="flex flex-wrap items-center gap-x-4 gap-y-1.5 pt-0.5">
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  onClick={handleExploreClick}
                  className="-ml-3 text-ink-muted hover:text-ink"
                >
                  Explore how it works
                </Button>
                <span className="font-mono text-[12px] text-ink-muted">
                  Supports single videos &amp; playlists
                </span>
              </div>
            </form>
          </div>

          {/* Right live preview */}
          <div className="min-w-0 lg:col-span-6">
            <div className="rounded-md border border-ink/20 bg-surface p-3.5 sm:p-5 flex flex-col gap-4 min-w-0">
              <div className="flex items-center justify-between gap-3 border-b border-dashed border-border pb-3 min-w-0">
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2 mb-1">
                    <Chip tone="highlight" mono>
                      {SAMPLE_COURSE_LABEL}
                    </Chip>
                    <span className="font-mono text-[11px] text-ink-muted tabular-nums">
                      4h 35m · 4 days
                    </span>
                  </div>
                  <p className="truncate font-serif text-[clamp(1rem,0.35vw+0.9rem,1.125rem)] font-medium text-ink">
                    {SAMPLE_COURSE_META.title}
                  </p>
                </div>
                <LoopProgressRing
                  progress={SAMPLE_COURSE_META.completedLessons / SAMPLE_COURSE_META.totalLessons}
                  size={48}
                  strokeWidth={4}
                  showValue
                  label="Sample course completion"
                />
              </div>

              <LectureTape
                segments={SAMPLE_TAPE_SEGMENTS}
                totalDurationSeconds={SAMPLE_COURSE_META.totalDurationSeconds}
                activeSegmentId={selectedSegId}
                onSegmentClick={(seg) => setSelectedSegId(seg.id)}
                showDayLegend
                heightClass="h-9"
              />

              <div className="grid gap-3 sm:grid-cols-5 min-w-0">
                {todayDay && (
                  <div className="min-w-0 sm:col-span-3">
                    <DayCard
                      dayNumber={todayDay.dayNumber}
                      title={todayDay.title}
                      totalDurationSeconds={todayDay.totalDurationSeconds}
                      targetDurationSeconds={todayDay.targetDurationSeconds}
                      itemCount={todayDay.itemCount}
                      isToday
                    />
                  </div>
                )}

                <div className="min-w-0 sm:col-span-2 rounded-md border border-border bg-bg p-3 sm:p-3.5 flex flex-col justify-between gap-3">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-[11px] uppercase tracking-[0.06em] text-ink-muted">
                      Streak
                    </span>
                    <span className="inline-flex items-center gap-1 font-mono text-[13px] font-semibold text-ink tabular-nums">
                      <FlameIcon size={16} />
                      {SAMPLE_COURSE_META.currentStreak}d
                    </span>
                  </div>
                  <StreakHeatmap cells={SAMPLE_COMPACT_HEATMAP} cellSize={9} />
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
