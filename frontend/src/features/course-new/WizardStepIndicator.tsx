import { Check } from 'lucide-react';
import { cn } from '@/lib/cn';

export type WizardStep = 'url' | 'availability' | 'generate';

const STEPS: Array<{ id: WizardStep; code: string; label: string }> = [
  { id: 'url', code: '01', label: 'URL' },
  { id: 'availability', code: '02', label: 'AVAILABILITY' },
  { id: 'generate', code: '03', label: 'GENERATE' },
];

export function WizardStepIndicator({ current }: { current: WizardStep }) {
  const currentIdx = STEPS.findIndex((s) => s.id === current);

  return (
    <nav aria-label="Course creation steps">
      <ol className="flex items-center gap-2 sm:gap-3">
        {STEPS.map((step, idx) => {
          const isComplete = idx < currentIdx;
          const isActive = idx === currentIdx;
          return (
            <li key={step.id} className="flex items-center gap-2 sm:gap-3 min-w-0">
              <div
                aria-current={isActive ? 'step' : undefined}
                className={cn(
                  'inline-flex items-center gap-1.5 rounded-sm border px-2.5 py-1.5 font-mono text-[11px] tracking-[0.08em] uppercase tabular-nums transition-colors duration-fast',
                  isActive
                    ? 'border-ink bg-surface text-ink font-semibold'
                    : isComplete
                      ? 'border-done/45 bg-[var(--done-wash)] text-done font-medium'
                      : 'border-border bg-bg text-ink-muted',
                )}
              >
                {isComplete ? (
                  <Check className="h-3.5 w-3.5 shrink-0" strokeWidth={2} aria-hidden="true" />
                ) : (
                  <span className={cn(isActive && 'text-accent-text')}>{step.code}</span>
                )}
                <span>{step.label}</span>
              </div>
              {idx < STEPS.length - 1 && (
                <span
                  aria-hidden="true"
                  className={cn('h-px w-4 sm:w-8 shrink-0', isComplete ? 'bg-done/60' : 'bg-border')}
                />
              )}
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
