import { describe, expect, it } from 'vitest';
import {
  computeOutlineDurationBreakdown,
  getSegmentDurationSeconds,
} from '../courseProgress';
import { formatDuration } from '../time';

describe('courseProgress remaining watch-time calculation', () => {
  it('derives 14m 55s (895s) for a topic from 10:15:26 to 10:30:21 instead of treating 10:30:21 as duration', () => {
    const start = 10 * 3600 + 15 * 60 + 26; // 36926
    const end = 10 * 3600 + 30 * 60 + 21; // 37821
    const dur = getSegmentDurationSeconds({ start_seconds: start, end_seconds: end });
    expect(dur).toBe(895);
    expect(formatDuration(dur)).toBe('15 min');
  });

  it('returns the exact outline duration when there is no progress (excludes pre-outline time)', () => {
    const result = computeOutlineDurationBreakdown([
      {
        start_seconds: 36926, // 10:15:26 (10h 15m before start is excluded)
        end_seconds: 37821,
        duration_seconds: 895,
        lessons: [{ duration_seconds: 895, watch_coverage_pct: 0, is_completed: false }],
      },
      {
        start_seconds: 37821,
        end_seconds: 39621,
        duration_seconds: 1800,
        lessons: [{ duration_seconds: 1800, watch_coverage_pct: 0, is_completed: false }],
      },
    ]);
    expect(result.outlineDurationSeconds).toBe(2695);
    expect(result.completedSeconds).toBe(0);
    expect(result.partialWatchedSeconds).toBe(0);
    expect(result.remainingSeconds).toBe(2695);
  });

  it('subtracts a completed topic/lesson exactly once even when watch_coverage_pct is low', () => {
    const result = computeOutlineDurationBreakdown([
      {
        lessons: [{ duration_seconds: 895.28, watch_coverage_pct: 1.23, is_completed: true }],
      },
      {
        lessons: [{ duration_seconds: 621.2, watch_coverage_pct: 0, is_completed: true }],
      },
      {
        lessons: [{ duration_seconds: 1200, watch_coverage_pct: 0, is_completed: false }],
      },
    ]);
    expect(result.completedSeconds).toBeCloseTo(1516.48, 2);
    expect(result.partialWatchedSeconds).toBe(0);
    expect(result.remainingSeconds).toBeCloseTo(1200, 2);
  });

  it('subtracts only the watched portion of a partially watched lesson', () => {
    const result = computeOutlineDurationBreakdown([
      {
        lessons: [{ duration_seconds: 980.8, watch_coverage_pct: 34.24, is_completed: false }],
      },
    ]);
    const expectedWatched = 980.8 * 0.3424;
    expect(result.partialWatchedSeconds).toBeCloseTo(expectedWatched, 2);
    expect(result.remainingSeconds).toBeCloseTo(980.8 - expectedWatched, 2);
  });

  it('excludes time before the starting point on real 43-topic outline shape (~8h 14m remaining vs 19h source)', () => {
    // Mirrors actual course: 43 topics starting at 36926.16s, sum 31484.24s, 2 done (1516.48s), 1 at 34.24% (980.8s)
    const remainingPool = 31484.24 - 895.28 - 621.2 - 980.8;
    const result = computeOutlineDurationBreakdown([
      { lessons: [{ start_seconds: 36926.16, end_seconds: 37821.44, duration_seconds: 895.28, watch_coverage_pct: 1.23, is_completed: true }] },
      { lessons: [{ start_seconds: 37821.44, end_seconds: 38442.64, duration_seconds: 621.2, watch_coverage_pct: 0, is_completed: true }] },
      { lessons: [{ start_seconds: 38442.64, end_seconds: 39423.44, duration_seconds: 980.8, watch_coverage_pct: 34.24, is_completed: false }] },
      { lessons: [{ start_seconds: 39423.44, end_seconds: 39423.44 + remainingPool, duration_seconds: remainingPool, watch_coverage_pct: 0, is_completed: false }] },
    ]);
    expect(formatDuration(result.remainingSeconds)).toBe('8h 14m');
  });

  it('produces zero remaining time when all topics are completed', () => {
    const result = computeOutlineDurationBreakdown([
      { lessons: [{ duration_seconds: 600, is_completed: true }] },
      { is_completed: true, duration_seconds: 1200, lessons: [] },
    ]);
    expect(result.remainingSeconds).toBe(0);
    expect(formatDuration(result.remainingSeconds)).toBe('0 min');
  });

  it('never produces negative values or NaN on missing, inverted, or invalid timestamps/coverage', () => {
    const result = computeOutlineDurationBreakdown([
      { lessons: [{ start_seconds: 500, end_seconds: 100, duration_seconds: null, watch_coverage_pct: 50 }] },
      { lessons: [{ start_seconds: Number.NaN, end_seconds: 200, duration_seconds: -10, watch_coverage_pct: 200 }] },
      { lessons: [{ start_seconds: 0, end_seconds: 600, duration_seconds: 600, watch_coverage_pct: Number.NaN }] },
      { lessons: [{ start_seconds: 0, end_seconds: 300, duration_seconds: 300, watch_coverage_pct: 150 }] },
      { lessons: [{ start_seconds: 0, end_seconds: 300, duration_seconds: 300, watch_coverage_pct: -20 }] },
    ]);
    expect(Number.isFinite(result.remainingSeconds)).toBe(true);
    expect(result.remainingSeconds).toBe(900); // 600 (NaN cov -> 0) + 0 (150% clamped to 100%) + 300 (-20% clamped to 0)
  });
});
