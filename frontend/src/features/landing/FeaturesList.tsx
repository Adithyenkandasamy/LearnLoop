import type { ReactNode } from 'react';
import {
  DayCard,
  LectureTape,
  LoopProgressRing,
  MarkerNote,
  StreakHeatmap,
  TimestampChip,
} from '@/components/learn';
import { FlameIcon } from '@/components/ui';
import { cn } from '@/lib/cn';
import {
  SAMPLE_COMPACT_HEATMAP,
  SAMPLE_DAYS,
  SAMPLE_QUIZ,
  SAMPLE_TAPE_SEGMENTS,
} from './sampleCourse';

interface FeatureEntry {
  number: string;
  title: string;
  description: string;
  artifact: ReactNode;
}

const FEATURES: FeatureEntry[] = [
  {
    number: '01',
    title: 'AI topic extraction',
    description:
      'Transcripts are analyzed in overlapping windows, reconciled into a clean outline, and snapped to real transcript timestamps so every topic maps to an actual moment in the video.',
    artifact: <LectureTape segments={SAMPLE_TAPE_SEGMENTS.slice(0, 5)} heightClass="h-9" showDayLegend />,
  },
  {
    number: '02',
    title: 'Personalized daily schedules',
    description:
      'Choose a daily study target and your study weekdays. A deterministic planner builds a balanced day-by-day sequence you can inspect, reset, or edit anytime.',
    artifact: (
      <DayCard
        dayNumber={SAMPLE_DAYS[1]?.dayNumber ?? 2}
        title={SAMPLE_DAYS[1]?.title ?? 'Backpropagation & loss functions'}
        totalDurationSeconds={3840}
        targetDurationSeconds={3600}
        itemCount={2}
        isToday
      />
    ),
  },
  {
    number: '03',
    title: 'Topic-boundary scheduling',
    description:
      'Instead of slicing a lecture at arbitrary clock marks, days end where concepts end. When a day runs past your target, Kramet Learn tells you why in plain language.',
    artifact: (
      <DayCard
        dayNumber={SAMPLE_DAYS[0]?.dayNumber ?? 1}
        title={SAMPLE_DAYS[0]?.title ?? 'Perceptrons, activations & chain rule'}
        totalDurationSeconds={4500}
        targetDurationSeconds={3600}
        itemCount={3}
        isCompleted
        overflowNote="Runs 15 min over target to keep Chain rule & graphs intact."
      />
    ),
  },
  {
    number: '04',
    title: 'Video-linked notes',
    description:
      'Structured summaries highlight key terms and pair them with clickable timestamps alongside your own markdown notes tied to the exact second you paused.',
    artifact: (
      <MarkerNote term="Computational graph" timestampSeconds={2912}>
        Local derivatives compose cleanly along each edge during reverse-mode differentiation.
      </MarkerNote>
    ),
  },
  {
    number: '05',
    title: 'AI quizzes',
    description:
      'Short multiple-choice checks verify every question against the transcript quote and jump straight back to the explanation when you miss one.',
    artifact: (
      <div className="rounded-md border border-border bg-surface p-4 flex flex-col gap-3">
        <div className="flex items-start justify-between gap-2">
          <p className="text-[14px] font-medium leading-snug text-ink">{SAMPLE_QUIZ.prompt}</p>
          <TimestampChip seconds={SAMPLE_QUIZ.evidenceSeconds} />
        </div>
        <ul className="flex flex-col gap-1.5 text-[13px]">
          {SAMPLE_QUIZ.options.map((opt, idx) => (
            <li
              key={opt}
              className={cn(
                'rounded-sm border px-3 py-1.5',
                idx === SAMPLE_QUIZ.correctIndex
                  ? 'border-done/60 bg-[var(--done-wash)] text-ink font-medium'
                  : 'border-border bg-bg text-ink-muted',
              )}
            >
              {opt}
            </li>
          ))}
        </ul>
      </div>
    ),
  },
  {
    number: '06',
    title: 'Streaks',
    description:
      'Timezone-aware streaks count unique minutes watched each local day—not rewatches—with one automatic freeze per rolling seven days so life does not wipe your rhythm.',
    artifact: (
      <div className="rounded-md border border-border bg-surface p-4 flex flex-col gap-3">
        <div className="flex items-center justify-between">
          <span className="inline-flex items-center gap-1.5 font-mono text-[13px] font-semibold text-ink tabular-nums">
            <FlameIcon size={18} />
            11-day streak
          </span>
          <span className="font-mono text-[11px] text-ink-muted">1 auto-freeze / 7 days</span>
        </div>
        <StreakHeatmap cells={SAMPLE_COMPACT_HEATMAP} cellSize={10} />
      </div>
    ),
  },
  {
    number: '07',
    title: 'Progress tracking',
    description:
      'Watch coverage is merged from deduplicated playback intervals and capped honestly at 2x speed. A lesson completes at 90% unique coverage, closing the loop ring at 100%.',
    artifact: (
      <div className="rounded-md border border-border bg-surface p-5 flex items-center justify-between gap-4">
        <div>
          <p className="font-mono text-[11px] uppercase tracking-[0.06em] text-ink-muted">
            Course completion
          </p>
          <p className="mt-1 font-serif text-[22px] font-medium text-ink tabular-nums">
            3 of 8 lessons done
          </p>
          <p className="mt-0.5 text-[13px] text-ink-muted">
            Unique coverage only · zero rewatch inflation
          </p>
        </div>
        <LoopProgressRing progress={3 / 8} size={68} strokeWidth={5} showValue />
      </div>
    ),
  },
];

export function FeaturesList() {
  return (
    <section id="features" className="border-b border-border bg-surface py-16 lg:py-24">
      <div className="mx-auto max-w-[1200px] px-5">
        <div className="max-w-[60ch] mb-12 lg:mb-16">
          <p className="font-mono text-[11px] uppercase tracking-[0.08em] text-ink-muted mb-2.5">What Kramet Learn builds for you</p>
          <h2 className="font-serif text-[30px] sm:text-[38px] font-medium text-ink">
            Built for finishing long technical lectures, not bookmarking them.
          </h2>
        </div>

        <ol className="flex flex-col divide-y divide-border border-t border-b border-border">
          {FEATURES.map((feat, idx) => {
            const flip = idx % 2 === 1;
            return (
              <li key={feat.number} className="grid items-center gap-8 py-10 lg:grid-cols-12 lg:gap-12 lg:py-12">
                <div className={cn('lg:col-span-6 flex flex-col gap-3', flip && 'lg:order-2')}>
                  <span className="font-mono text-[12px] font-semibold tracking-[0.08em] text-accent-text tabular-nums">{feat.number}</span>
                  <h3 className="font-serif text-[24px] sm:text-[28px] font-medium text-ink">{feat.title}</h3>
                  <p className="max-w-[50ch] text-[15px] leading-[1.65] text-ink-muted">{feat.description}</p>
                </div>
                <div className={cn('lg:col-span-6', flip && 'lg:order-1')}>
                  <div className="rounded-md bg-bg p-3 sm:p-4 border border-border">{feat.artifact}</div>
                </div>
              </li>
            );
          })}
        </ol>
      </div>
    </section>
  );
}
