import { useState, type CSSProperties, type FormEvent } from 'react';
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
    <section className="relative overflow-x-clip border-b border-border bg-bg isolate">
      {/* Subtle ambient dot grid fading softly at the edges */}
      <div className="kl-hero-dots pointer-events-none absolute inset-0 -z-10" aria-hidden="true" />
      {/* Soft warm glow behind the preview card */}
      <div
        className="kl-hero-glow pointer-events-none absolute -right-32 top-0 -z-10 h-[640px] w-[640px] rounded-full opacity-90"
        aria-hidden="true"
      />

      <div className="mx-auto w-full max-w-[1440px] px-4 sm:px-6 lg:px-8 xl:px-12 py-[clamp(2.5rem,6vh,5rem)]">
        <div className="grid items-center gap-10 lg:grid-cols-12 lg:gap-12 xl:gap-16">
          {/* Left editorial column */}
          <div className="min-w-0 lg:col-span-6 flex flex-col gap-6">
            <h1
              className="kl-reveal font-serif text-[clamp(2.5rem,4.5vw,4.5rem)] font-normal leading-[1.03] tracking-[-0.025em] text-text"
              style={{ '--kl-delay': '0ms' } as CSSProperties}
            >
              Turn any YouTube lecture into a learning journey you{' '}
              <span className="relative inline-block whitespace-nowrap italic font-normal">
                actually finish
                <svg
                  viewBox="0 0 260 14"
                  fill="none"
                  xmlns="http://www.w3.org/2000/svg"
                  aria-hidden="true"
                  className="pointer-events-none absolute -bottom-1 left-0 w-full h-[10px]"
                  preserveAspectRatio="none"
                >
                  <path
                    className="kl-underline-path"
                    d="M2 10C62 4.5 154 3.2 258 8.2"
                    stroke="var(--accent)"
                    strokeWidth="2.4"
                    strokeLinecap="round"
                  />
                </svg>
              </span>
              .
            </h1>

            <p
              className="kl-reveal max-w-[58ch] text-[clamp(0.975rem,0.25vw+0.92rem,1.0625rem)] leading-[1.65] text-text-secondary"
              style={{ '--kl-delay': '80ms' } as CSSProperties}
            >
              Paste a YouTube video, choose your daily study time, and let AI transform hours of
              content into structured lessons.
            </p>

            <form
              onSubmit={handleSubmit}
              noValidate
              className="kl-reveal flex flex-col gap-3 pt-1 max-w-[58ch]"
              style={{ '--kl-delay': '160ms' } as CSSProperties}
            >
              <div className="flex flex-col sm:flex-row sm:items-start gap-2.5">
                <Input
                  type="url"
                  value={urlInput}
                  onChange={(e) => {
                    setUrlInput(e.target.value);
                    if (error) setError(null);
                  }}
                  placeholder="https://www.youtube.com/watch?v=..."
                  aria-label="YouTube video or playlist URL"
                  leftAdornment={<Link2 className="h-[18px] w-[18px]" strokeWidth={1.75} />}
                  error={error ?? undefined}
                  containerClassName="min-w-0 flex-1"
                />
                <Button
                  type="submit"
                  variant="primary"
                  size="md"
                  rightIcon={<ArrowRight className="h-[18px] w-[18px]" strokeWidth={1.75} />}
                  className="w-full sm:w-auto sm:shrink-0"
                >
                  Start learning
                </Button>
              </div>

              <div
                className="kl-reveal flex flex-wrap items-center gap-x-5 gap-y-2 pt-0.5"
                style={{ '--kl-delay': '240ms' } as CSSProperties}
              >
                <button
                  type="button"
                  onClick={handleExploreClick}
                  className="inline-flex items-center gap-1.5 rounded-sm text-[14px] font-medium text-text-muted hover:text-text transition-colors duration-fast focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-bg"
                >
                  Explore how it works
                </button>
                <span className="text-[13px] text-text-muted">
                  Supports single videos &amp; playlists
                </span>
              </div>
            </form>
          </div>

          {/* Right cohesive sample-course preview */}
          <div
            className="kl-reveal min-w-0 lg:col-span-6"
            style={{ '--kl-delay': '200ms' } as CSSProperties}
          >
            <div className="rounded-card kl-surface-card border divide-y divide-border overflow-hidden min-w-0">
              <div className="p-5 flex items-center justify-between gap-4 min-w-0">
                <div className="min-w-0 space-y-1.5">
                  <div className="flex flex-wrap items-center gap-2">
                    <Chip tone="neutral" mono>
                      {SAMPLE_COURSE_LABEL}
                    </Chip>
                    <span className="text-[12px] text-text-muted tabular-nums">
                      4h 35m · 4 days
                    </span>
                  </div>
                  <p className="truncate font-sans text-[17px] font-semibold text-text">
                    {SAMPLE_COURSE_META.title}
                  </p>
                </div>
                <LoopProgressRing
                  progress={SAMPLE_COURSE_META.completedLessons / SAMPLE_COURSE_META.totalLessons}
                  size={52}
                  strokeWidth={4.5}
                  showValue
                  label="Sample course completion"
                />
              </div>

              <div className="p-5">
                <LectureTape
                  segments={SAMPLE_TAPE_SEGMENTS}
                  totalDurationSeconds={SAMPLE_COURSE_META.totalDurationSeconds}
                  activeSegmentId={selectedSegId}
                  onSegmentClick={(seg) => setSelectedSegId(seg.id)}
                  showDayLegend
                  heightClass="h-9"
                />
              </div>

              <div className="grid divide-y sm:divide-y-0 sm:divide-x divide-border sm:grid-cols-5 min-w-0">
                {todayDay && (
                  <div className="min-w-0 sm:col-span-3 p-5">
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

                <div className="min-w-0 sm:col-span-2 p-5 flex flex-col justify-between gap-3">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-[11px] font-semibold uppercase tracking-[0.06em] text-text-muted">
                      Streak
                    </span>
                    <span className="inline-flex items-center gap-1 text-[14px] font-semibold text-text tabular-nums">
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
