import type { LessonDetailDTO } from '@/hooks';
import { formatTimestamp } from '@/lib/time';

export type TimelineInput = number | Date | string | null | undefined;

export type TimelineEntryKind = 'lesson-start' | 'note';

export interface ParsedTimestamp {
  raw: TimelineInput;
  kind: 'seconds' | 'date' | 'missing' | 'invalid';
  valid: boolean;
  seconds: number | null;
  epochMs: number | null;
  label: string;
}

export interface TimelineEntry {
  id: string;
  title: string;
  kind: TimelineEntryKind;
  start: ParsedTimestamp;
  end: ParsedTimestamp | null;
  isLive: boolean;
  durationSeconds: number | null;
  durationLabel: string | null;
  valid: boolean;
}

const INVALID_LABEL = '--:--';
const NUMERIC_STRING_RE = /^[+-]?\d+(?:\.\d+)?$/;

function makeInvalid(raw: TimelineInput): ParsedTimestamp {
  return {
    raw,
    kind: 'invalid',
    valid: false,
    seconds: null,
    epochMs: null,
    label: INVALID_LABEL,
  };
}

function makeMissing(raw: TimelineInput): ParsedTimestamp {
  return {
    raw,
    kind: 'missing',
    valid: false,
    seconds: null,
    epochMs: null,
    label: INVALID_LABEL,
  };
}

function formatUtcClock(date: Date): string {
  const hh = String(date.getUTCHours()).padStart(2, '0');
  const mm = String(date.getUTCMinutes()).padStart(2, '0');
  const ss = String(date.getUTCSeconds()).padStart(2, '0');
  return `${hh}:${mm}:${ss}`;
}

/**
 * Parses numeric video-offset seconds or full ISO/Date timestamps into a safe descriptor.
 * Never throws; invalid values produce `valid: false` and `label: '--:--'`.
 */
export function parseTimelineInput(value: TimelineInput): ParsedTimestamp {
  if (value === null || value === undefined) {
    return makeMissing(value);
  }

  if (typeof value === 'number') {
    if (!Number.isFinite(value) || value < 0) {
      return makeInvalid(value);
    }
    return {
      raw: value,
      kind: 'seconds',
      valid: true,
      seconds: value,
      epochMs: null,
      label: formatTimestamp(value),
    };
  }

  if (value instanceof Date) {
    const ms = value.getTime();
    if (!Number.isFinite(ms)) {
      return makeInvalid(value);
    }
    return {
      raw: value,
      kind: 'date',
      valid: true,
      seconds: null,
      epochMs: ms,
      label: formatUtcClock(value),
    };
  }

  if (typeof value === 'string') {
    const trimmed = value.trim();
    if (trimmed.length === 0) {
      return makeInvalid(value);
    }

    if (NUMERIC_STRING_RE.test(trimmed)) {
      const parsed = Number(trimmed);
      if (!Number.isFinite(parsed) || parsed < 0) {
        return makeInvalid(value);
      }
      return {
        raw: value,
        kind: 'seconds',
        valid: true,
        seconds: parsed,
        epochMs: null,
        label: formatTimestamp(parsed),
      };
    }

    const ms = Date.parse(trimmed);
    if (!Number.isFinite(ms)) {
      return makeInvalid(value);
    }
    return {
      raw: value,
      kind: 'date',
      valid: true,
      seconds: null,
      epochMs: ms,
      label: formatUtcClock(new Date(ms)),
    };
  }

  return makeInvalid(value);
}

/**
 * Computes exact elapsed seconds between two parsed timestamps.
 * Supports UTC epoch deltas across midnight boundaries for ISO/Date values.
 * Returns null if either endpoint is invalid, kinds mismatch, or end < start.
 */
export function computeDurationSeconds(
  start: ParsedTimestamp,
  end: ParsedTimestamp,
): number | null {
  if (!start.valid || !end.valid) {
    return null;
  }

  if (start.kind === 'seconds' && end.kind === 'seconds') {
    if (start.seconds === null || end.seconds === null) return null;
    const delta = end.seconds - start.seconds;
    return Number.isFinite(delta) && delta >= 0 ? delta : null;
  }

  if (start.kind === 'date' && end.kind === 'date') {
    if (start.epochMs === null || end.epochMs === null) return null;
    const delta = (end.epochMs - start.epochMs) / 1000;
    return Number.isFinite(delta) && delta >= 0 ? delta : null;
  }

  return null;
}

/**
 * Formats a duration in seconds concisely:
 * - 0 -> "0m"
 * - < 60s -> "${s}s"
 * - < 60m -> "${Math.round(s / 60)}m"
 * - >= 60m -> "${h}h" or "${h}h ${m}m"
 */
export function formatTimelineDuration(
  durationSeconds: number | null | undefined,
): string | null {
  if (
    typeof durationSeconds !== 'number' ||
    !Number.isFinite(durationSeconds) ||
    durationSeconds < 0
  ) {
    return null;
  }

  const totalSeconds = Math.floor(durationSeconds);
  if (totalSeconds === 0) {
    return '0m';
  }

  if (totalSeconds < 60) {
    return `${totalSeconds}s`;
  }

  const roundedMinutes = Math.round(totalSeconds / 60);
  if (roundedMinutes < 60) {
    return `${roundedMinutes}m`;
  }

  const hours = Math.floor(roundedMinutes / 60);
  const minutes = roundedMinutes % 60;
  return minutes === 0 ? `${hours}h` : `${hours}h ${minutes}m`;
}

/**
 * Builds a single normalized TimelineEntry from raw numeric or ISO/Date inputs.
 */
export function createTimelineEntry(input: {
  id: string;
  title: string;
  start: TimelineInput;
  end?: TimelineInput;
  kind?: TimelineEntryKind;
}): TimelineEntry {
  const start = parseTimelineInput(input.start);
  const kind: TimelineEntryKind = input.kind ?? 'note';

  if (input.end === null || input.end === undefined) {
    return {
      id: input.id,
      title: input.title,
      kind,
      start,
      end: null,
      isLive: true,
      durationSeconds: null,
      durationLabel: null,
      valid: start.valid,
    };
  }

  const rawEnd = parseTimelineInput(input.end);
  const durationSeconds = computeDurationSeconds(start, rawEnd);
  const invertedOrMismatch = start.valid && rawEnd.valid && durationSeconds === null;
  const end = invertedOrMismatch ? makeInvalid(input.end) : rawEnd;

  return {
    id: input.id,
    title: input.title,
    kind,
    start,
    end,
    isLive: false,
    durationSeconds,
    durationLabel: formatTimelineDuration(durationSeconds),
    valid: start.valid && end.valid && durationSeconds !== null,
  };
}

function isValidNonNegativeNumber(value: unknown): value is number {
  return typeof value === 'number' && Number.isFinite(value) && value >= 0;
}

/**
 * Builds the ordered timeline entries for a lesson's Times tab.
 * - First entry: "Lesson start" from `start_seconds` to `end_seconds` (if valid & >= start, else LIVE).
 * - Following entries: AI + user notes with non-null timestamps, sorted ascending (invalid last),
 *   each spanning to the next valid note timestamp >= start, else `lesson.end_seconds` if valid & >= start, else LIVE.
 */
export function buildLessonTimeline(
  lesson: Pick<LessonDetailDTO, 'start_seconds' | 'end_seconds' | 'ai_notes' | 'user_notes'>,
): TimelineEntry[] {
  const lessonStartValid = isValidNonNegativeNumber(lesson.start_seconds);
  const lessonEndValid = isValidNonNegativeNumber(lesson.end_seconds);
  const lessonEndForRange =
    lessonStartValid && lessonEndValid && lesson.end_seconds >= lesson.start_seconds
      ? lesson.end_seconds
      : null;

  const entries: TimelineEntry[] = [
    createTimelineEntry({
      id: 'lesson-start',
      title: 'Lesson start',
      kind: 'lesson-start',
      start: lesson.start_seconds,
      end: lessonEndForRange,
    }),
  ];

  const stampedNotes = [...lesson.ai_notes, ...lesson.user_notes]
    .filter((note) => note.timestamp_seconds !== null && note.timestamp_seconds !== undefined)
    .sort((a, b) => {
      const aTs = a.timestamp_seconds;
      const bTs = b.timestamp_seconds;
      if (isValidNonNegativeNumber(aTs)) {
        return isValidNonNegativeNumber(bTs) ? aTs - bTs : -1;
      }
      return isValidNonNegativeNumber(bTs) ? 1 : 0;
    });

  for (let i = 0; i < stampedNotes.length; i += 1) {
    const note = stampedNotes[i]!;
    const startValue = note.timestamp_seconds;
    const startValid = isValidNonNegativeNumber(startValue);

    let endValue: number | null = null;
    if (startValid) {
      for (let j = i + 1; j < stampedNotes.length; j += 1) {
        const candidate = stampedNotes[j]!.timestamp_seconds;
        if (isValidNonNegativeNumber(candidate) && candidate >= startValue) {
          endValue = candidate;
          break;
        }
      }

      if (endValue === null && lessonEndValid && lesson.end_seconds >= startValue) {
        endValue = lesson.end_seconds;
      }
    }

    entries.push(
      createTimelineEntry({
        id: note.id,
        title: note.title,
        kind: 'note',
        start: startValue,
        end: endValue,
      }),
    );
  }

  return entries;
}
