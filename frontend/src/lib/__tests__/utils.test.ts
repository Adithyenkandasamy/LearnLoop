import { describe, expect, it } from 'vitest';
import { formatDuration, formatTimeRange, formatTimestamp, parseTimestamp } from '../time';
import { isValidYouTubeUrl, parseYouTubeUrl } from '../urlParser';

describe('time helpers', () => {
  it('formats mm:ss and hh:mm:ss', () => {
    expect(formatTimestamp(0)).toBe('0:00');
    expect(formatTimestamp(75)).toBe('1:15');
    expect(formatTimestamp(3661)).toBe('1:01:01');
    expect(formatTimeRange(252, 1185)).toBe('4:12–19:45');
  });

  it('formats durations concisely', () => {
    expect(formatDuration(0)).toBe('0 min');
    expect(formatDuration(45)).toBe('45s');
    expect(formatDuration(2520)).toBe('42 min');
    expect(formatDuration(4500)).toBe('1h 15m');
    expect(formatDuration(3600)).toBe('1h');
  });

  it('parses timestamps safely', () => {
    expect(parseTimestamp('4:12')).toBe(252);
    expect(parseTimestamp('1:02:03')).toBe(3723);
    expect(parseTimestamp('4:99')).toBeNull();
    expect(parseTimestamp('bad')).toBeNull();
  });
});

describe('urlParser', () => {
  it('parses watch, youtu.be, shorts, embed, and playlist URLs', () => {
    expect(parseYouTubeUrl('https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=90')).toMatchObject({
      kind: 'video',
      videoId: 'dQw4w9WgXcQ',
      startSeconds: 90,
    });
    expect(parseYouTubeUrl('https://youtu.be/dQw4w9WgXcQ?t=1m30s')).toMatchObject({
      kind: 'video',
      videoId: 'dQw4w9WgXcQ',
      startSeconds: 90,
    });
    expect(parseYouTubeUrl('https://www.youtube.com/shorts/dQw4w9WgXcQ')?.videoId).toBe('dQw4w9WgXcQ');
    expect(parseYouTubeUrl('https://www.youtube.com/embed/dQw4w9WgXcQ')?.videoId).toBe('dQw4w9WgXcQ');
    expect(
      parseYouTubeUrl('https://www.youtube.com/playlist?list=PL1234567890abcdef'),
    ).toMatchObject({
      kind: 'playlist',
      playlistId: 'PL1234567890abcdef',
    });
  });

  it('rejects non-YouTube or invalid URLs', () => {
    expect(isValidYouTubeUrl('https://vimeo.com/123456')).toBe(false);
    expect(isValidYouTubeUrl('https://youtube.com/watch?v=short')).toBe(false);
    expect(isValidYouTubeUrl('')).toBe(false);
  });
});
