import { LectureTape } from '@/components/learn';
import { Chip } from '@/components/ui';
import {
  SAMPLE_COURSE_LABEL,
  SAMPLE_COURSE_META,
  SAMPLE_SPLIT_CONFLICTS,
  SAMPLE_TAPE_SEGMENTS,
} from './sampleCourse';

export function BoundaryExplainer() {
  return (
    <section className="border-b border-border bg-surface py-16 lg:py-24">
      <div className="mx-auto max-w-[1200px] px-5 flex flex-col gap-10">
        <div className="max-w-[62ch]">
          <div className="flex items-center gap-2 mb-2.5">
            <span className="font-mono text-[11px] uppercase tracking-[0.08em] text-ink-muted">
              Scheduling philosophy
            </span>
            <Chip tone="highlight" mono>
              {SAMPLE_COURSE_LABEL}
            </Chip>
          </div>
          <h2 className="font-serif text-[30px] sm:text-[38px] font-medium text-ink">
            Why not equal-time splits?
          </h2>
          <p className="mt-3 text-[15px] leading-[1.65] text-ink-muted">
            Chopping a 4h 35m lecture into rigid 60-minute chunks forces you to stop mid-proof and
            spend the next evening re-learning the setup. Kramet Learn treats concept boundaries as the
            unit of scheduling.
          </p>
        </div>

        <div className="grid gap-6 lg:grid-cols-2">
          {/* Left: Arbitrary 60-minute equal splits */}
          <div className="rounded-md border border-dashed border-danger/55 bg-bg p-5 sm:p-6 flex flex-col gap-5">
            <div className="flex items-center justify-between gap-2">
              <h3 className="font-serif text-[21px] font-medium text-ink">
                Arbitrary 60-minute cuts
              </h3>
              <Chip tone="danger" mono>
                Breaks mid-concept
              </Chip>
            </div>

            <div className="flex flex-col gap-2">
              <div
                className="flex h-11 w-full overflow-hidden rounded-sm border border-dashed border-danger/55 bg-surface-2"
                aria-label="Arbitrary 60-minute equal splits timeline"
              >
                {['60m', '60m', '60m', '60m', '35m'].map((label, idx) => (
                  <div
                    key={`${label}-${idx}`}
                    style={{ width: idx < 4 ? '21.8%' : '12.8%' }}
                    className={`h-full flex items-center justify-center font-mono text-[11px] text-ink-muted tabular-nums ${
                      idx > 0 ? 'border-l-2 border-dashed border-danger' : ''
                    }`}
                  >
                    {label}
                  </div>
                ))}
              </div>
              <p className="font-mono text-[11px] text-danger">
                Hard cut lines fall at 60:00, 120:00, 180:00, and 240:00 regardless of topic.
              </p>
            </div>

            <ul className="flex flex-col gap-3 border-t border-dashed border-border pt-4">
              {SAMPLE_SPLIT_CONFLICTS.map((item) => (
                <li key={item.cutLabel} className="flex flex-col gap-1 text-[14px]">
                  <div className="flex items-center gap-2 flex-wrap">
                    <span className="font-mono text-[11px] font-semibold text-danger border border-danger/40 bg-[var(--danger-wash)] rounded-sm px-1.5 py-0.5 tabular-nums">
                      Cut at {item.cutLabel}
                    </span>
                    <span className="font-medium text-ink">{item.topicTitle}</span>
                    <span className="font-mono text-[11px] text-ink-muted tabular-nums">
                      ({item.rangeLabel})
                    </span>
                  </div>
                  <p className="text-[13px] text-ink-muted">{item.note}</p>
                </li>
              ))}
            </ul>
          </div>

          {/* Right: Kramet Learn boundary-aware plan */}
          <div className="rounded-md border border-ink/30 bg-bg p-5 sm:p-6 flex flex-col gap-5">
            <div className="flex items-center justify-between gap-2">
              <h3 className="font-serif text-[21px] font-medium text-ink">
                Kramet Learn boundary-aware plan
              </h3>
              <Chip tone="done" mono>
                Topics intact
              </Chip>
            </div>

            <LectureTape
              segments={SAMPLE_TAPE_SEGMENTS}
              totalDurationSeconds={SAMPLE_COURSE_META.totalDurationSeconds}
              showDayLegend
              heightClass="h-11"
            />

            <ul className="flex flex-col gap-3 border-t border-dashed border-border pt-4 text-[14px]">
              <li className="flex items-start justify-between gap-3">
                <div>
                  <span className="font-mono text-[11px] font-semibold text-done uppercase tracking-[0.06em] tabular-nums">
                    DAY 01 · 75m
                  </span>
                  <p className="text-[13px] text-ink-muted mt-0.5">
                    Finishes <strong className="text-ink font-medium">Chain rule &amp; computational graphs</strong> in one sitting instead of splitting at 60:00.
                  </p>
                </div>
                <span className="font-mono text-[11px] text-ink-muted shrink-0 tabular-nums">
                  +15m
                </span>
              </li>
              <li className="flex items-start justify-between gap-3">
                <div>
                  <span className="font-mono text-[11px] font-semibold text-ink uppercase tracking-[0.06em] tabular-nums">
                    DAY 02 · 64m
                  </span>
                  <p className="text-[13px] text-ink-muted mt-0.5">
                    Starts cleanly at reverse-mode backpropagation and finishes cross-entropy loss.
                  </p>
                </div>
                <span className="font-mono text-[11px] text-ink-muted shrink-0 tabular-nums">
                  +4m
                </span>
              </li>
            </ul>

            <p className="text-[12px] text-ink-muted rounded-sm border border-border bg-surface px-3 py-2">
              Only topics longer than 1.5x your daily target are split—and strictly at subtopic
              boundaries, labeled <span className="font-mono text-ink">Part 1 of 2</span>.
            </p>
          </div>
        </div>
      </div>
    </section>
  );
}
