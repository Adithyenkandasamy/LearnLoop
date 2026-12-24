import { useState, type FormEvent } from 'react';
import { ArrowLeft, ArrowRight } from 'lucide-react';
import { Button, Card, Input, SelectableChip } from '@/components/ui';
import type { CoursePreviewDTO } from '@/hooks';
import { formatDuration } from '@/lib/time';

const PRESET_MINUTES = [30, 45, 60, 90, 120];
const WEEKDAYS = [
  { id: 0, label: 'Mon' },
  { id: 1, label: 'Tue' },
  { id: 2, label: 'Wed' },
  { id: 3, label: 'Thu' },
  { id: 4, label: 'Fri' },
  { id: 5, label: 'Sat' },
  { id: 6, label: 'Sun' },
];

export function StudyAvailabilityStep({
  preview,
  startTimeSeconds = 0,
  dailyTarget,
  onDailyTargetChange,
  studyWeekdays,
  onStudyWeekdaysChange,
  onBack,
  onGenerate,
  isCreating,
  error,
}: {
  preview: CoursePreviewDTO;
  startTimeSeconds?: number;
  dailyTarget: number;
  onDailyTargetChange: (minutes: number) => void;
  studyWeekdays: number[];
  onStudyWeekdaysChange: (days: number[]) => void;
  onBack: () => void;
  onGenerate: () => void;
  isCreating: boolean;
  error: string | null;
}) {
  const [customInput, setCustomInput] = useState(String(dailyTarget));
  const [localError, setLocalError] = useState<string | null>(null);

  const handlePreset = (mins: number) => {
    setLocalError(null);
    setCustomInput(String(mins));
    onDailyTargetChange(mins);
  };

  const handleCustomChange = (raw: string) => {
    setCustomInput(raw);
    const parsed = Number.parseInt(raw, 10);
    if (!Number.isFinite(parsed) || parsed < 5 || parsed > 600) {
      setLocalError('Enter a daily study time between 5 and 600 minutes.');
      return;
    }
    setLocalError(null);
    onDailyTargetChange(parsed);
  };

  const toggleWeekday = (dayId: number) => {
    if (studyWeekdays.includes(dayId)) {
      if (studyWeekdays.length === 1) {
        setLocalError('Select at least one study day per week.');
        return;
      }
      setLocalError(null);
      onStudyWeekdaysChange(studyWeekdays.filter((d) => d !== dayId));
    } else {
      setLocalError(null);
      onStudyWeekdaysChange([...studyWeekdays, dayId].sort((a, b) => a - b));
    }
  };

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    const parsed = Number.parseInt(customInput, 10);
    if (!Number.isFinite(parsed) || parsed < 5 || parsed > 600) {
      setLocalError('Enter a daily study time between 5 and 600 minutes.');
      return;
    }
    if (studyWeekdays.length === 0) {
      setLocalError('Select at least one study day per week.');
      return;
    }
    setLocalError(null);
    onDailyTargetChange(parsed);
    onGenerate();
  };

  const rawDuration =
    typeof preview.duration_seconds === 'number' && preview.duration_seconds > 0
      ? preview.duration_seconds
      : 0;
  const remainingSeconds =
    rawDuration > 0 ? Math.max(0, rawDuration - Math.max(0, startTimeSeconds)) : 0;
  const totalMinutes = remainingSeconds / 60;
  const estDays =
    totalMinutes > 0 && dailyTarget >= 5 ? Math.max(1, Math.ceil(totalMinutes / dailyTarget)) : null;

  return (
    <Card variant="index" className="p-4 sm:p-5 min-w-0">
      <form onSubmit={handleSubmit} className="space-y-5 sm:space-y-6 min-w-0">
        <div className="space-y-1 border-b border-dashed border-border pb-4 min-w-0">
          <p className="font-mono text-[11px] uppercase tracking-[0.08em] text-ink-muted">
            Step 2 · Study availability
          </p>
          <h2 className="font-serif text-[clamp(1.25rem,1.1rem+0.5vw,1.375rem)] font-medium text-ink">
            Set your daily pace
          </h2>
          <p className="text-[13px] text-ink-muted break-words sm:truncate">
            {preview.title}
            {remainingSeconds > 0
              ? startTimeSeconds > 0
                ? ` · ${formatDuration(remainingSeconds)} remaining`
                : ` · ${formatDuration(remainingSeconds)}`
              : ''}
          </p>
        </div>

        <div className="space-y-3">
          <p className="text-[13px] font-medium text-ink">Daily study time</p>
          <div className="flex flex-wrap gap-2">
            {PRESET_MINUTES.map((mins) => (
              <SelectableChip
                key={mins}
                mono
                selected={dailyTarget === mins && customInput === String(mins)}
                onClick={() => handlePreset(mins)}
              >
                {mins}m
              </SelectableChip>
            ))}
          </div>
          <div className="w-full sm:max-w-[min(100%,13rem)]">
            <Input
              label="Custom minutes per day"
              type="number"
              min={5}
              max={600}
              inputMode="numeric"
              value={customInput}
              onChange={(e) => handleCustomChange(e.target.value)}
              hint="5 to 600 minutes"
            />
          </div>
        </div>

        <div className="space-y-2.5">
          <p className="text-[13px] font-medium text-ink">Study weekdays</p>
          <div className="flex flex-wrap gap-2" role="group" aria-label="Study weekdays">
            {WEEKDAYS.map((day) => (
              <SelectableChip
                key={day.id}
                mono
                selected={studyWeekdays.includes(day.id)}
                onClick={() => toggleWeekday(day.id)}
              >
                {day.label}
              </SelectableChip>
            ))}
          </div>
        </div>

        {estDays !== null && (
          <div className="rounded-sm border border-border bg-surface-2 px-3.5 py-2.5 text-[13px] text-ink break-words">
            <span className="font-mono font-medium tabular-nums">
              ~{estDays} {estDays === 1 ? 'study day' : 'study days'} estimated
            </span>{' '}
            <span className="text-ink-muted">
              (rough estimate based on{' '}
              {startTimeSeconds > 0 ? 'remaining duration' : 'total duration'}; final plan aligns
              to topic boundaries)
            </span>
          </div>
        )}

        {(localError || error) && (
          <p
            role="alert"
            className="rounded-sm border border-danger/35 bg-danger-soft px-3.5 py-2.5 text-[13px] text-danger"
          >
            {localError ?? error}
          </p>
        )}

        <div className="flex flex-col-reverse sm:flex-row sm:items-center justify-between gap-2.5 sm:gap-3 border-t border-dashed border-border pt-4">
          <Button
            variant="ghost"
            className="w-full sm:w-auto"
            leftIcon={<ArrowLeft className="h-4 w-4" strokeWidth={1.5} />}
            onClick={onBack}
            disabled={isCreating}
          >
            Back
          </Button>
          <Button
            type="submit"
            variant="primary"
            className="w-full sm:w-auto"
            loading={isCreating}
            rightIcon={<ArrowRight className="h-4 w-4" strokeWidth={1.5} />}
          >
            Generate Course
          </Button>
        </div>
      </form>
    </Card>
  );
}
