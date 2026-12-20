import { useMemo } from 'react';
import { formatDuration } from '@/lib/time';

export const COMMON_TIMEZONES = [
  'UTC',
  'America/New_York',
  'America/Chicago',
  'America/Denver',
  'America/Los_Angeles',
  'America/Toronto',
  'America/Sao_Paulo',
  'Europe/London',
  'Europe/Paris',
  'Europe/Berlin',
  'Europe/Amsterdam',
  'Europe/Stockholm',
  'Asia/Kolkata',
  'Asia/Dubai',
  'Asia/Singapore',
  'Asia/Tokyo',
  'Asia/Seoul',
  'Australia/Sydney',
  'Pacific/Auckland',
];

export function detectBrowserTimezone(): string {
  try {
    return Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC';
  } catch {
    return 'UTC';
  }
}

export function useTimezoneOptions(): Array<{ value: string; label: string }> {
  return useMemo(() => {
    const detected = detectBrowserTimezone();
    const list = COMMON_TIMEZONES.includes(detected)
      ? COMMON_TIMEZONES
      : [detected, ...COMMON_TIMEZONES];
    return list.map((tz) => ({ value: tz, label: tz.replace(/_/g, ' ') }));
  }, []);
}

export function formatShortDate(isoDate: string | null | undefined): string {
  if (!isoDate) return '';
  const parts = isoDate.split('-').map((n) => Number.parseInt(n, 10));
  if (parts.length !== 3) return isoDate;
  const date = new Date(parts[0] ?? 2026, (parts[1] ?? 1) - 1, parts[2] ?? 1);
  return date.toLocaleDateString(undefined, { month: 'short', day: 'numeric' });
}

export function formatHours(minutes: number): string {
  if (!Number.isFinite(minutes) || minutes <= 0) return '0m';
  return formatDuration(minutes * 60);
}

export function extractApiErrorMessage(err: unknown, fallback = 'Something went wrong.'): string {
  if (err instanceof Error && err.message) return err.message;
  return fallback;
}
