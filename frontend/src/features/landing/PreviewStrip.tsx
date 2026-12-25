import { useState } from 'react';
import { DayCard, LectureTape, LoopProgressRing, MarkerNote, StreakHeatmap, TimestampChip } from '@/components/learn';
import { Chip, FlameIcon, Tabs, type TabItem } from '@/components/ui';
import { formatTimeRange } from '@/lib/time';
import {
  SAMPLE_COURSE_LABEL,
  SAMPLE_COURSE_META,
  SAMPLE_DAYS,
  SAMPLE_NOTES,
  SAMPLE_STREAK_HEATMAP,
  SAMPLE_TAPE_SEGMENTS,
} from './sampleCourse';

type PreviewTab = 'breakdown' | 'plan' | 'player' | 'dashboard';

const PREVIEW_TABS: ReadonlyArray<TabItem<PreviewTab>> = [
  { value: 'breakdown', label: 'Topic Breakdown' },
  { value: 'plan', label: 'Daily Plan' },
  { value: 'player', label: 'Player with Notes' },
  { value: 'dashboard', label: 'Dashboard' },
];

export function PreviewStrip() {
  const [activeTab, setActiveTab] = useState<PreviewTab>('breakdown');
  const [activeSegId, setActiveSegId] = useState<string>('t3');
  const [seekSeconds, setSeekSeconds] = useState<number>(2912);

  const selectedSegment =
    SAMPLE_TAPE_SEGMENTS.find((s) => s.id === activeSegId) ?? SAMPLE_TAPE_SEGMENTS[0];

  const t3Span = 4500 - 2640; // 1860s segment duration
  const progressPct = Math.min(100, Math.max(6, ((seekSeconds - 2640) / t3Span) * 100));

  return (
    <section id="preview" className="scroll-mt-[72px] border-b border-border bg-bg py-[clamp(3rem,6vw,5rem)]">
      <div className="mx-auto w-full max-w-[1440px] px-4 sm:px-6 lg:px-8 xl:px-12 flex flex-col gap-6 sm:gap-8">
        <div className="flex flex-col gap-3 md:flex-row md:items-end md:justify-between">
          <div className="max-w-[60ch] min-w-0 space-y-2">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-[12px] font-medium text-text-muted">Inside the workspace</span>
              <Chip tone="neutral" mono>{SAMPLE_COURSE_LABEL}</Chip>
            </div>
            <h2 className="font-serif text-[clamp(2rem,2.8vw,2.75rem)] font-normal leading-[1.12] text-text">
              One lecture, organized four ways.
            </h2>
          </div>
          <p className="text-[13px] text-text-muted">Interactive preview using illustrative sample data</p>
        </div>

        <Tabs items={PREVIEW_TABS} value={activeTab} onValueChange={setActiveTab} ariaLabel="Product preview views" />

        <div className="rounded-card kl-surface-card border p-5 sm:p-7 min-w-0 overflow-x-clip">
          {activeTab === 'breakdown' && (
            <div className="flex flex-col gap-5 min-w-0">
              <div className="flex flex-wrap items-baseline justify-between gap-2 min-w-0">
                <h3 className="font-sans text-[18px] font-semibold text-text min-w-0">
                  {SAMPLE_COURSE_META.title}
                </h3>
                <span className="text-[12px] text-text-muted tabular-nums">
                  {SAMPLE_TAPE_SEGMENTS.length} topics extracted from transcript
                </span>
              </div>
              <LectureTape
                segments={SAMPLE_TAPE_SEGMENTS}
                totalDurationSeconds={SAMPLE_COURSE_META.totalDurationSeconds}
                activeSegmentId={activeSegId}
                onSegmentClick={(seg) => setActiveSegId(seg.id)}
                showDayLegend
                heightClass="h-11"
              />
              {selectedSegment && (
                <div className="flex flex-wrap items-center justify-between gap-3 pt-4 border-t border-border min-w-0">
                  <div className="flex flex-wrap items-center gap-2.5 min-w-0">
                    <span className="text-[11px] font-semibold uppercase tracking-[0.06em] text-accent-text tabular-nums shrink-0">
                      DAY {String(selectedSegment.dayNumber).padStart(2, '0')}
                    </span>
                    <span className="text-[15px] font-medium text-text break-words">{selectedSegment.title}</span>
                  </div>
                  <span className="text-[12px] text-text-muted tabular-nums shrink-0">
                    {formatTimeRange(selectedSegment.startSeconds, selectedSegment.endSeconds)}
                  </span>
                </div>
              )}
            </div>
          )}

          {activeTab === 'plan' && (
            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4 min-w-0">
              {SAMPLE_DAYS.map((day) => (
                <DayCard key={day.dayNumber} {...day} />
              ))}
            </div>
          )}

          {activeTab === 'player' && (
            <div className="grid gap-6 lg:grid-cols-12 min-w-0">
              <div className="lg:col-span-7 min-w-0">
                <div className="min-h-[200px] aspect-video w-full max-w-full rounded-card border border-border bg-surface-2 p-5 sm:p-6 flex flex-col justify-between gap-3 min-w-0">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="text-[12px] text-text-muted">
                      {SAMPLE_COURSE_LABEL} · Lesson 03
                    </span>
                    <TimestampChip seconds={seekSeconds} active />
                  </div>
                  <div className="max-w-[46ch] min-w-0 space-y-1.5">
                    <p className="font-serif text-[clamp(1.25rem,1.6vw,1.75rem)] leading-snug text-text">
                      Chain rule &amp; computational graphs
                    </p>
                    <p className="text-[14px] leading-relaxed text-text-secondary line-clamp-2 sm:line-clamp-none">
                      Playback starts at 44:00 and stops cleanly at 75:00 with notes synced beside the video.
                    </p>
                  </div>
                  <div className="flex items-center gap-3">
                    <div className="h-1.5 flex-1 rounded-full bg-track overflow-hidden">
                      <div
                        className="h-full bg-accent transition-[width] duration-base ease-paper"
                        style={{ width: `${progressPct}%` }}
                      />
                    </div>
                    <span className="text-[12px] text-text-muted tabular-nums">75:00</span>
                  </div>
                </div>
              </div>
              <div className="lg:col-span-5 flex flex-col gap-3 min-w-0">
                <p className="text-[12px] font-medium text-text-muted">
                  Click a timestamp to jump
                </p>
                {SAMPLE_NOTES.map((note) => (
                  <MarkerNote key={note.id} term={note.term} timestampSeconds={note.timestampSeconds} onSeek={setSeekSeconds}>
                    {note.body}
                  </MarkerNote>
                ))}
              </div>
            </div>
          )}

          {activeTab === 'dashboard' && (
            <div className="grid gap-6 lg:grid-cols-12 items-start divide-y lg:divide-y-0 lg:divide-x divide-border min-w-0">
              <div className="lg:col-span-4 min-w-0 flex flex-col gap-4 lg:pr-6">
                <div className="flex items-center justify-between gap-3 min-w-0">
                  <div className="min-w-0 space-y-1">
                    <p className="text-[12px] font-medium text-text-muted">Daily study goal</p>
                    <p className="font-sans text-[22px] font-semibold text-text tabular-nums">
                      {SAMPLE_COURSE_META.todayMinutes} / {SAMPLE_COURSE_META.dailyGoalMinutes} min
                    </p>
                  </div>
                  <LoopProgressRing
                    progress={SAMPLE_COURSE_META.todayMinutes / SAMPLE_COURSE_META.dailyGoalMinutes}
                    size={60}
                    strokeWidth={5}
                    showValue
                    label="Sample daily goal progress"
                  />
                </div>
                <div className="border-t border-border pt-3.5 flex flex-wrap items-center justify-between gap-2 text-[13px]">
                  <span className="inline-flex items-center gap-1.5 font-medium text-streak-text tabular-nums">
                    <FlameIcon size={18} />
                    {SAMPLE_COURSE_META.currentStreak}-day streak
                  </span>
                  <span className="text-[12px] text-text-muted tabular-nums">1 freeze available</span>
                </div>
              </div>
              <div className="lg:col-span-8 min-w-0 pt-5 lg:pt-0 lg:pl-6">
                <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1 mb-3">
                  <p className="text-[12px] font-medium text-text-muted">
                    12-week consistency · {SAMPLE_COURSE_LABEL}
                  </p>
                  <span className="text-[12px] text-text-muted">Dashed border marks auto-freeze</span>
                </div>
                <StreakHeatmap cells={SAMPLE_STREAK_HEATMAP} cellSize={12} />
              </div>
            </div>
          )}
        </div>
      </div>
    </section>
  );
}
