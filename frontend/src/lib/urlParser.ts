import type { SourceType } from '@/types';

export interface ParsedYouTubeUrl {
  kind: SourceType;
  youtubeId: string;
  videoId: string | null;
  playlistId: string | null;
  startSeconds: number | null;
  normalizedUrl: string;
}

const VIDEO_ID_RE = /^[A-Za-z0-9_-]{11}$/;
const PLAYLIST_ID_RE = /^[A-Za-z0-9_-]{12,64}$/;
const ALLOWED_HOSTS = new Set([
  'youtube.com',
  'www.youtube.com',
  'm.youtube.com',
  'music.youtube.com',
  'youtu.be',
  'www.youtu.be',
  'youtube-nocookie.com',
  'www.youtube-nocookie.com',
]);

function parseStartParam(raw: string | null): number | null {
  if (!raw) return null;
  const cleaned = raw.trim().toLowerCase();
  if (/^\d+$/.test(cleaned)) {
    const sec = Number.parseInt(cleaned, 10);
    return Number.isFinite(sec) && sec >= 0 ? sec : null;
  }
  const match = /^(?:(\d+)h)?(?:(\d+)m)?(?:(\d+)s)?$/.exec(cleaned);
  if (!match) return null;
  const h = Number.parseInt(match[1] ?? '0', 10);
  const m = Number.parseInt(match[2] ?? '0', 10);
  const s = Number.parseInt(match[3] ?? '0', 10);
  const total = h * 3600 + m * 60 + s;
  return total > 0 ? total : null;
}

/**
 * Mirrors backend YouTube URL parsing & validation for watch, youtu.be,
 * shorts, embed, live, and playlist URLs.
 */
export function parseYouTubeUrl(input: string): ParsedYouTubeUrl | null {
  const trimmed = input.trim();
  if (!trimmed) return null;

  let url: URL;
  try {
    url = new URL(trimmed.startsWith('http') ? trimmed : `https://${trimmed}`);
  } catch {
    return null;
  }

  if (url.protocol !== 'https:' && url.protocol !== 'http:') return null;

  const host = url.hostname.toLowerCase();
  if (!ALLOWED_HOSTS.has(host)) return null;

  const listParam = url.searchParams.get('list');
  const validPlaylistId = listParam && PLAYLIST_ID_RE.test(listParam) ? listParam : null;
  const startSeconds = parseStartParam(url.searchParams.get('t') ?? url.searchParams.get('start'));

  let videoId: string | null = null;
  const segments = url.pathname.split('/').filter(Boolean);

  if (host === 'youtu.be' || host === 'www.youtu.be') {
    const candidate = segments[0] ?? '';
    if (VIDEO_ID_RE.test(candidate)) {
      videoId = candidate;
    }
  } else if (url.pathname === '/watch') {
    const candidate = url.searchParams.get('v') ?? '';
    if (VIDEO_ID_RE.test(candidate)) {
      videoId = candidate;
    }
  } else if (
    segments.length >= 2 &&
    (segments[0] === 'embed' || segments[0] === 'shorts' || segments[0] === 'live' || segments[0] === 'v')
  ) {
    const candidate = segments[1] ?? '';
    if (VIDEO_ID_RE.test(candidate)) {
      videoId = candidate;
    }
  }

  if (url.pathname === '/playlist' && validPlaylistId) {
    return {
      kind: 'playlist',
      youtubeId: validPlaylistId,
      videoId: null,
      playlistId: validPlaylistId,
      startSeconds: null,
      normalizedUrl: `https://www.youtube.com/playlist?list=${validPlaylistId}`,
    };
  }

  if (videoId) {
    return {
      kind: 'video',
      youtubeId: videoId,
      videoId,
      playlistId: validPlaylistId,
      startSeconds,
      normalizedUrl: `https://www.youtube.com/watch?v=${videoId}`,
    };
  }

  if (validPlaylistId) {
    return {
      kind: 'playlist',
      youtubeId: validPlaylistId,
      videoId: null,
      playlistId: validPlaylistId,
      startSeconds: null,
      normalizedUrl: `https://www.youtube.com/playlist?list=${validPlaylistId}`,
    };
  }

  return null;
}

export function isValidYouTubeUrl(input: string): boolean {
  return parseYouTubeUrl(input) !== null;
}
