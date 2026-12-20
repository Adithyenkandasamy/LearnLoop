import { formatDuration } from '@/lib/time';

export type StartPointMode = 'beginning' | 'offset';

export function computeStartTimeSeconds(
  mode: StartPointMode,
  hoursRaw: string,
  minutesRaw: string,
): number {
  if (mode === 'beginning') return 0;
  const h = Number.parseInt(hoursRaw || '0', 10);
  const m = Number.parseInt(minutesRaw || '0', 10);
  if (!Number.isFinite(h) || !Number.isFinite(m) || h < 0 || m < 0) return -1;
  return h * 3600 + m * 60;
}

export function validateStartPoint(
  mode: StartPointMode,
  hoursRaw: string,
  minutesRaw: string,
  durationSeconds?: number,
): string | null {
  if (mode === 'beginning') return null;
  const h = hoursRaw.trim() === '' ? 0 : Number.parseInt(hoursRaw, 10);
  const m = minutesRaw.trim() === '' ? 0 : Number.parseInt(minutesRaw, 10);
  if (!Number.isFinite(h) || !Number.isFinite(m) || h < 0 || m < 0) {
    return 'Hours and minutes cannot be negative.';
  }
  if (m > 59) {
    return 'Minutes must be between 0 and 59.';
  }
  const total = h * 3600 + m * 60;
  if (
    typeof durationSeconds === 'number' &&
    durationSeconds > 0 &&
    total >= durationSeconds
  ) {
    return `Starting point must be shorter than the video duration (${formatDuration(durationSeconds)}).`;
  }
  return null;
}
