function clampSeconds(seconds: number): number {
  if (!Number.isFinite(seconds) || seconds < 0) {
    return 0;
  }
  return Math.floor(seconds);
}

/**
 * Formats seconds as mm:ss (or hh:mm:ss when >= 1 hour).
 */
export function formatTimestamp(seconds: number): string {
  const total = clampSeconds(seconds);
  const hours = Math.floor(total / 3600);
  const minutes = Math.floor((total % 3600) / 60);
  const secs = total % 60;

  const mm = String(minutes).padStart(hours > 0 ? 2 : 1, '0');
  const ss = String(secs).padStart(2, '0');

  if (hours > 0) {
    return `${hours}:${mm}:${ss}`;
  }
  return `${mm}:${ss}`;
}

/**
 * Always formats seconds as hh:mm:ss.
 */
export function formatHMS(seconds: number): string {
  const total = clampSeconds(seconds);
  const hours = Math.floor(total / 3600);
  const minutes = Math.floor((total % 3600) / 60);
  const secs = total % 60;
  return `${String(hours).padStart(2, '0')}:${String(minutes).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;
}

/**
 * Formats a start–end timestamp range, e.g. "04:12–19:45".
 */
export function formatTimeRange(startSeconds: number, endSeconds: number): string {
  return `${formatTimestamp(startSeconds)}–${formatTimestamp(endSeconds)}`;
}

/**
 * Formats a duration in seconds into concise human text, e.g. "1h 15m", "42 min", "45s".
 */
export function formatDuration(seconds: number, style: 'short' | 'compact' = 'short'): string {
  const total = clampSeconds(seconds);
  if (total === 0) return style === 'compact' ? '0m' : '0 min';

  const hours = Math.floor(total / 3600);
  const minutes = Math.round((total % 3600) / 60);

  if (total < 60) {
    return `${total}s`;
  }

  if (hours === 0) {
    return style === 'compact' ? `${minutes}m` : `${minutes} min`;
  }

  if (minutes === 0) {
    return `${hours}h`;
  }

  if (minutes === 60) {
    return `${hours + 1}h`;
  }

  return `${hours}h ${minutes}m`;
}

/**
 * Parses an mm:ss or hh:mm:ss string into seconds, or null if invalid.
 */
export function parseTimestamp(value: string): number | null {
  const parts = value.trim().split(':');
  if (parts.length < 2 || parts.length > 3) return null;

  const nums = parts.map((p) => Number.parseInt(p, 10));
  if (nums.some((n) => !Number.isFinite(n) || n < 0)) return null;

  if (parts.length === 2) {
    const [m, s] = nums;
    if (m === undefined || s === undefined || s >= 60) return null;
    return m * 60 + s;
  }

  const [h, m, s] = nums;
  if (h === undefined || m === undefined || s === undefined || m >= 60 || s >= 60) return null;
  return h * 3600 + m * 60 + s;
}
