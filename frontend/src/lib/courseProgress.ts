export interface LessonDurationLike {
  start_seconds?: number | null;
  end_seconds?: number | null;
  duration_seconds?: number | null;
  watch_coverage_pct?: number | null;
  is_completed?: boolean;
}

export interface TopicDurationLike {
  start_seconds?: number | null;
  end_seconds?: number | null;
  duration_seconds?: number | null;
  is_completed?: boolean;
  lessons?: ReadonlyArray<LessonDurationLike>;
}

export interface OutlineDurationBreakdown {
  outlineDurationSeconds: number;
  completedSeconds: number;
  partialWatchedSeconds: number;
  remainingSeconds: number;
  totalItems: number;
  completedItems: number;
}

/**
 * Resolves a topic or lesson duration strictly in seconds.
 * Prefers a reliable positive `duration_seconds`; otherwise derives `end_seconds - start_seconds`.
 * Never treats an absolute timestamp (e.g. 10:15:26) as a duration, and never returns negative or NaN.
 */
export function getSegmentDurationSeconds(item: {
  start_seconds?: number | null;
  end_seconds?: number | null;
  duration_seconds?: number | null;
}): number {
  if (
    typeof item.duration_seconds === 'number' &&
    Number.isFinite(item.duration_seconds) &&
    item.duration_seconds > 0
  ) {
    return item.duration_seconds;
  }

  if (
    typeof item.start_seconds === 'number' &&
    Number.isFinite(item.start_seconds) &&
    item.start_seconds >= 0 &&
    typeof item.end_seconds === 'number' &&
    Number.isFinite(item.end_seconds) &&
    item.end_seconds >= item.start_seconds
  ) {
    return item.end_seconds - item.start_seconds;
  }

  return 0;
}

/**
 * Computes exact remaining watch time from the course outline itself (in seconds).
 *
 * - Time before the outline's first topic is never included.
 * - Completed lessons/topics contribute 0 remaining seconds (subtracted exactly once).
 * - Partially watched lessons subtract only `duration * clamp(watch_coverage_pct, 0, 100) / 100`.
 * - Rounding is deferred until final display formatting.
 */
export function computeOutlineDurationBreakdown(
  topics: ReadonlyArray<TopicDurationLike>,
): OutlineDurationBreakdown {
  let outlineDurationSeconds = 0;
  let completedSeconds = 0;
  let partialWatchedSeconds = 0;
  let remainingSeconds = 0;
  let totalItems = 0;
  let completedItems = 0;

  for (const topic of topics) {
    const lessons = topic.lessons ?? [];
    if (lessons.length > 0) {
      for (const lesson of lessons) {
        totalItems += 1;
        const duration = getSegmentDurationSeconds(lesson);
        outlineDurationSeconds += duration;

        if (lesson.is_completed) {
          completedItems += 1;
          completedSeconds += duration;
          continue;
        }

        const rawCov = lesson.watch_coverage_pct;
        const covPct =
          typeof rawCov === 'number' && Number.isFinite(rawCov)
            ? Math.min(100, Math.max(0, rawCov))
            : 0;
        const watched = Math.min(duration, Math.max(0, duration * (covPct / 100)));
        partialWatchedSeconds += watched;
        remainingSeconds += Math.max(0, duration - watched);
      }
    } else {
      totalItems += 1;
      const duration = getSegmentDurationSeconds(topic);
      outlineDurationSeconds += duration;
      if (topic.is_completed) {
        completedItems += 1;
        completedSeconds += duration;
      } else {
        remainingSeconds += duration;
      }
    }
  }

  return {
    outlineDurationSeconds,
    completedSeconds,
    partialWatchedSeconds,
    remainingSeconds: Math.max(0, remainingSeconds),
    totalItems,
    completedItems,
  };
}
