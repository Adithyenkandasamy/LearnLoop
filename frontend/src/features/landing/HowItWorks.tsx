const STEPS = [
  {
    number: '01',
    title: 'Paste a YouTube lecture or playlist',
    description:
      'Drop in any standard watch URL, short link, or playlist. If captions are unavailable, upload an SRT or VTT file—or paste a plain transcript yourself.',
  },
  {
    number: '02',
    title: 'Choose your daily study target',
    description:
      'Pick how many minutes you want to study per session and which weekdays you plan to show up. Kramet Learn records progress in your local IANA timezone.',
  },
  {
    number: '03',
    title: 'Review the extracted topic outline',
    description:
      'Inspect topics, subtopics, and snapped timestamps before you begin. Rename lessons, adjust boundaries, reorder items, or merge short segments freely.',
  },
  {
    number: '04',
    title: 'Study one boundary-aware day at a time',
    description:
      'The player opens straight to the lesson start timestamp and pauses at the end, paired with structured notes, timestamped personal notes, and a grounded assistant.',
  },
  {
    number: '05',
    title: 'Verify retention and keep your streak',
    description:
      'Take short quizzes anchored to exact quotes from the lecture, replay explanations in one click, and close your daily loop ring as unique watch coverage builds.',
  },
] as const;

export function HowItWorks() {
  return (
    <section id="how-it-works" className="border-b border-border bg-bg py-16 lg:py-24">
      <div className="mx-auto max-w-[1200px] px-5">
        <div className="grid gap-12 lg:grid-cols-12">
          <div className="lg:col-span-4 lg:sticky lg:top-24 self-start">
            <p className="font-mono text-[11px] uppercase tracking-[0.08em] text-ink-muted mb-2.5">
              How it works
            </p>
            <h2 className="font-serif text-[30px] sm:text-[36px] font-medium text-ink">
              Five steps from raw link to steady habit.
            </h2>
            <p className="mt-3 text-[15px] leading-[1.6] text-ink-muted max-w-[38ch]">
              No bloated setup wizard. You stay in control of the transcript, the outline, and the
              pace.
            </p>
          </div>

          <ol className="lg:col-span-8 relative flex flex-col">
            {STEPS.map((step, idx) => {
              const isLast = idx === STEPS.length - 1;
              return (
                <li key={step.number} className="relative flex gap-6 pb-9 last:pb-0">
                  <div className="flex flex-col items-center shrink-0">
                    <span className="inline-flex h-10 w-10 items-center justify-center rounded-sm border border-ink bg-surface font-mono text-[12px] font-semibold text-ink tabular-nums">
                      {step.number}
                    </span>
                    {!isLast && (
                      <span
                        className="mt-2 w-px flex-1 bg-border"
                        aria-hidden="true"
                      />
                    )}
                  </div>
                  <div className="pt-1 pb-2 max-w-[56ch]">
                    <h3 className="font-serif text-[21px] font-medium text-ink leading-snug">
                      {step.title}
                    </h3>
                    <p className="mt-1.5 text-[15px] leading-[1.6] text-ink-muted">
                      {step.description}
                    </p>
                  </div>
                </li>
              );
            })}
          </ol>
        </div>
      </div>
    </section>
  );
}
