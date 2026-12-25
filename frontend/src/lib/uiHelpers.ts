const SAFE_URL_PROTOCOLS = new Set(['http:', 'https:', 'mailto:']);
const ENCODED_BYPASS_RE = /%(?:09|0a|0d|5c|2f%2f)/i;
const INTERNAL_ORIGIN = 'https://kramet.invalid';

function hasControlChars(value: string): boolean {
  for (let i = 0; i < value.length; i += 1) {
    const code = value.charCodeAt(i);
    if (code <= 0x1f || code === 0x7f) {
      return true;
    }
  }
  return false;
}

export function clampProgress(value: number): number {
  if (!Number.isFinite(value)) return 0;
  return Math.min(100, Math.max(0, value));
}

/**
 * Validates that a candidate navigation target is strictly a safe, same-origin
 * relative path (starting with a single "/"). Rejects protocol-relative URLs,
 * backslashes, ASCII control chars (incl. tabs/newlines), encoded bypasses,
 * external schemes, and malformed URLs.
 */
export function isSafeInternalPath(rawPath: string | null | undefined): rawPath is string {
  if (typeof rawPath !== 'string') return false;
  if (!rawPath || rawPath !== rawPath.trim()) return false;
  if (hasControlChars(rawPath)) return false;
  if (rawPath.includes('\\')) return false;
  if (!rawPath.startsWith('/') || rawPath.startsWith('//')) return false;
  const pathOnly = rawPath.split(/[?#]/, 1)[0] ?? '';
  if (ENCODED_BYPASS_RE.test(pathOnly)) return false;

  try {
    const parsed = new URL(rawPath, INTERNAL_ORIGIN);
    if (parsed.origin !== INTERNAL_ORIGIN) return false;
    if (!parsed.pathname.startsWith('/') || parsed.pathname.startsWith('//')) return false;
    return true;
  } catch {
    return false;
  }
}

export function getSafeInternalRedirect(
  rawPath: string | null | undefined,
  fallback = '/dashboard',
): string {
  return isSafeInternalPath(rawPath) ? rawPath : fallback;
}

export function sanitizeMarkdownUrl(rawUrl: string): string | null {
  if (typeof rawUrl !== 'string') return null;
  const trimmed = rawUrl.trim();
  if (!trimmed || hasControlChars(trimmed) || trimmed.includes('\\')) return null;

  if (trimmed.startsWith('#')) {
    return trimmed;
  }
  if (trimmed.startsWith('/')) {
    return isSafeInternalPath(trimmed) ? trimmed : null;
  }
  try {
    const parsed = new URL(trimmed);
    if (SAFE_URL_PROTOCOLS.has(parsed.protocol.toLowerCase())) {
      return parsed.href;
    }
    return null;
  } catch {
    return null;
  }
}
