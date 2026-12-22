import { Input } from '@/components/ui';
import { formatDuration, formatHMS } from '@/lib/time';
import { computeStartTimeSeconds, type StartPointMode } from './startPoint';

export function StartPointSelector({
  mode,
  onModeChange,
  hours,
  onHoursChange,
  minutes,
  onMinutesChange,
  durationSeconds,
  error,
}: {
  mode: StartPointMode;
  onModeChange: (next: StartPointMode) => void;
  hours: string;
  onHoursChange: (value: string) => void;
  minutes: string;
  onMinutesChange: (value: string) => void;
  durationSeconds?: number;
  error?: string | null;
}) {
  const computed = computeStartTimeSeconds(mode, hours, minutes);
  const remaining =
    mode === 'offset' &&
    typeof durationSeconds === 'number' &&
    durationSeconds > 0 &&
    computed >= 0 &&
    computed < durationSeconds
      ? durationSeconds - computed
      : null;

  return (
    <fieldset className="space-y-3 border-t border-dashed border-border pt-4">
      <legend className="text-[14px] font-medium text-ink">
        Where would you like to start watching?
      </legend>

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
        <label
          className={`flex cursor-pointer items-center gap-2.5 rounded-sm border px-3.5 py-2.5 text-[13px] min-w-0 transition-colors ${
            mode === 'beginning'
              ? 'border-ink bg-surface-2 text-ink font-medium'
              : 'border-border bg-bg text-ink-muted hover:border-ink/40'
          }`}
        >
          <input
            type="radio"
            name="start-point-mode"
            value="beginning"
            checked={mode === 'beginning'}
            onChange={() => onModeChange('beginning')}
            className="accent-ink shrink-0"
          />
          <span className="min-w-0 break-words">Start from the beginning</span>
        </label>

        <label
          className={`flex cursor-pointer items-center gap-2.5 rounded-sm border px-3.5 py-2.5 text-[13px] min-w-0 transition-colors ${
            mode === 'offset'
              ? 'border-ink bg-surface-2 text-ink font-medium'
              : 'border-border bg-bg text-ink-muted hover:border-ink/40'
          }`}
        >
          <input
            type="radio"
            name="start-point-mode"
            value="offset"
            checked={mode === 'offset'}
            onChange={() => onModeChange('offset')}
            className="accent-ink shrink-0"
          />
          <span className="min-w-0 break-words">I&apos;ve already watched some part</span>
        </label>
      </div>

      {mode === 'offset' && (
        <div className="space-y-2.5 rounded-sm border border-border bg-bg p-3 sm:p-3.5">
          <div className="grid grid-cols-2 sm:flex sm:flex-wrap sm:items-end gap-3">
            <div className="min-w-0 sm:w-[min(100%,7.5rem)] sm:flex-none">
              <Input
                label="Hours (HH)"
                type="number"
                min={0}
                inputMode="numeric"
                placeholder="00"
                value={hours}
                onChange={(e) => onHoursChange(e.target.value)}
              />
            </div>
            <div className="min-w-0 sm:w-[min(100%,7.5rem)] sm:flex-none">
              <Input
                label="Minutes (MM)"
                type="number"
                min={0}
                max={59}
                inputMode="numeric"
                placeholder="00"
                value={minutes}
                onChange={(e) => onMinutesChange(e.target.value)}
              />
            </div>
            {computed >= 0 && (
              <div className="col-span-2 sm:col-span-1 sm:pb-2 font-mono text-[12px] text-ink-muted tabular-nums min-w-0 break-words">
                Start at <span className="text-ink font-medium">{formatHMS(computed)}</span>
                {remaining !== null && (
                  <span> · {formatDuration(remaining)} remaining</span>
                )}
              </div>
            )}
          </div>
          {error && (
            <p role="alert" className="text-[12px] text-danger">
              {error}
            </p>
          )}
        </div>
      )}
    </fieldset>
  );
}
