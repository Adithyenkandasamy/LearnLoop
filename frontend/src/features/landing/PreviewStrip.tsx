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

  return (
    <section id="preview" className="border-b border-border bg-bg py-16 lg:py-24">
      <div className="mx-auto max-w-[1200px] px-5 flex flex-col gap-8">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
          <div className="max-w-[58ch]">
            <div className="flex items-center gap-2 mb-2.5">
              <span className="font-mono text-[11px] uppercase tracking-[0.08em] text-ink-muted">Inside the workspace</span>
              <Chip tone="highlight" mono>{SAMPLE_COURSE_LABEL}</Chip>
            </div>
            <h2 className="font-serif text-[30px] sm:text-[36px] font-medium text-ink">
              One lecture, organized four ways.
            </h2>
          </div>
          <p className="font-mono text-[12px] text-ink-muted">Interactive preview using illustrative sample data</p>
        </div>

        <Tabs items={PREVIEW_TABS} value={activeTab} onValueChange={setActiveTab} ariaLabel="Product preview views" />

        <div className="rounded-md border border-border bg-surface p-5 sm:p-7">
          {activeTab === 'breakdown' && (
            <div className="flex flex-col gap-5">
              <div className="flex flex-wrap items-baseline justify-between gap-2">
                <h3 className="font-serif text-[22px] font-medium text-ink">{SAMPLE_COURSE_META.title}</h3>
                <span className="font-mono text-[12px] text-ink-muted tabular-nums">
                  {SAMPLE_TAPE_SEGMENTS.length} topics extracted from transcript
                </span>
              </div>
              <LectureTape
                segments={SAMPLE_TAPE_SEGMENTS}
                totalDurationSeconds={SAMPLE_COURSE_META.totalDurationSeconds}
                activeSegmentId={activeSegId}
                onSegmentClick={(seg) => setActiveSegId(seg.id)}
                showDayLegend
                heightClass="h-12"
              />
              {selectedSegment && (
                <div className="flex flex-wrap items-center justify-between gap-3 rounded-sm border border-border bg-bg px-4 py-3">
                  <div className="flex flex-wrap items-center gap-2.5">
                    <span className="font-mono text-[11px] font-semibold uppercase tracking-[0.06em] text-accent-text tabular-nums">
                      DAY {String(selectedSegment.dayNumber).padStart(2, '0')}
                    </span>
                    <span className="font-medium text-ink">{selectedSegment.title}</span>
                  </div>
                  <span className="font-mono text-[12px] text-ink-muted tabular-nums">
                    {formatTimeRange(selectedSegment.startSeconds, selectedSegment.endSeconds)}
                  </span>
                </div>
              )}
            </div>
          )}

          {activeTab === 'plan' && (
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              {SAMPLE_DAYS.map((day) => (
                <DayCard key={day.dayNumber} {...day} />
              ))}
            </div>
          )}

          {activeTab === 'player' && (
            <div className="grid gap-6 lg:grid-cols-12">
              <div className="lg:col-span-7">
                <div className="aspect-video rounded-md border border-ink/25 bg-surface-2 p-5 flex flex-col justify-between">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-[11px] uppercase tracking-[0.06em] text-ink-muted">
                      {SAMPLE_COURSE_LABEL} · Lesson 03
                    </span>
                    <TimestampChip seconds={seekSeconds} active />
                  </div>
                  <div className="max-w-[38ch]">
                    <p className="font-serif text-[22px] leading-snug text-ink">
                      Chain rule &amp; computational graphs
                    </p>
                    <p className="mt-1 text-[13px] text-ink-muted">
                      Playback starts at 44:00 and stops cleanly at 75:00 with notes synced beside the video.
                    </p>
                  </div>
                  <div className="flex items-center gap-3">
                    <div className="h-1.5 flex-1 rounded-full bg-border overflow-hidden">
                      <div
                        className="h-full bg-accent transition-all duration-base"
                        style={{ width: `${Math.min(100, Math.max(8, ((seekSeconds - 2640) / 4800) * 100))}%` }}
                      />
                    </div>
                    <span className="font-mono text-[11px] text-ink-muted tabular-nums">75:00</span>
                  </div>
                </div>
              </div>
              <div className="lg:col-span-5 flex flex-col gap-3">
                <p className="font-mono text-[11px] uppercase tracking-[0.08em] text-ink-muted">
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
            <div className="grid gap-6 lg:grid-cols-12 items-start">
              <div className="lg:col-span-4 flex flex-col gap-4 rounded-md border border-border bg-bg p-4">
                <div className="flex items-center justify-between gap-3">
                  <div>
                    <p className="font-mono text-[11px] uppercase tracking-[0.06em] text-ink-muted">Daily study goal</p>
                    <p className="mt-1 font-serif text-[26px] font-medium text-ink tabular-nums">
                      {SAMPLE_COURSE_META.todayMinutes} / {SAMPLE_COURSE_META.dailyGoalMinutes} min
                    </p>
                  </div>
                  <LoopProgressRing
                    progress={SAMPLE_COURSE_META.todayMinutes / SAMPLE_COURSE_META.dailyGoalMinutes}
                    size={64}
                    strokeWidth={5}
                    showValue
                    label="Sample daily goal progress"
                  />
                </div>
                <div className="border-t border-dashed border-border pt-3 flex items-center justify-between text-[13px]">
                  <span className="inline-flex items-center gap-1.5 font-medium text-ink">
                    <FlameIcon size={18} />
                    {SAMPLE_COURSE_META.currentStreak}-day streak
                  </span>
                  <span className="font-mono text-[12px] text-ink-muted tabular-nums">1 freeze available</span>
                </div>
              </div>
              <div className="lg:col-span-8 rounded-md border border-border bg-bg p-4">
                <div className="flex items-center justify-between gap-2 mb-3">
                  <p className="font-mono text-[11px] uppercase tracking-[0.06em] text-ink-muted">
                    12-week consistency · {SAMPLE_COURSE_LABEL}
                  </p>
                  <span className="font-mono text-[11px] text-ink-muted">Dashed border marks auto-freeze</span>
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
