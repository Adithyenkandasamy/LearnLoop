import { describe, expect, it } from 'vitest';
import {
  getSafeInternalRedirect,
  isSafeInternalPath,
  sanitizeMarkdownUrl,
} from '../uiHelpers';

describe('safe internal redirect validation', () => {
  it.each([
    '/dashboard',
    '/courses/123',
    '/courses/new?url=https%3A%2F%2Fwww.youtube.com%2Fwatch%3Fv%3DdQw4w9WgXcQ',
    '/courses/123/lessons/456#notes',
    '/',
  ])('accepts legitimate internal path %s', (path) => {
    expect(isSafeInternalPath(path)).toBe(true);
    expect(getSafeInternalRedirect(path, '/dashboard')).toBe(path);
  });

  it.each([
    '//evil.example/phish',
    '///evil.example/phish',
    '/\\evil.example/phish',
    '\\/evil.example/phish',
    'https://evil.example/phish',
    'http://evil.example/phish',
    'javascript:alert(1)',
    'data:text/html,<script>alert(1)</script>',
    'vbscript:msgbox(1)',
    '/dashboard\t/evil',
    '/dashboard\n/evil',
    '/dashboard\r/evil',
    '/dashboard\u0000evil',
    '/%5cevil.example',
    '/%09/evil.example',
    '/%0a/evil.example',
    '/%0d/evil.example',
    '/%2f%2fevil.example',
    ' /dashboard',
    '/dashboard ',
    '',
    'dashboard',
  ])('rejects malicious or malformed redirect %j', (bad) => {
    expect(isSafeInternalPath(bad)).toBe(false);
    expect(getSafeInternalRedirect(bad, '/dashboard')).toBe('/dashboard');
  });

  it('rejects null and undefined safely', () => {
    expect(getSafeInternalRedirect(null, '/fallback')).toBe('/fallback');
    expect(getSafeInternalRedirect(undefined, '/fallback')).toBe('/fallback');
  });
});

describe('sanitizeMarkdownUrl hardening', () => {
  it('rejects backslash, tab, newline, and control-character bypasses', () => {
    expect(sanitizeMarkdownUrl('/\\evil.example')).toBeNull();
    expect(sanitizeMarkdownUrl('//evil.example')).toBeNull();
    expect(sanitizeMarkdownUrl('/ok\tpath')).toBeNull();
    expect(sanitizeMarkdownUrl('java\tscript:alert(1)')).toBeNull();
    expect(sanitizeMarkdownUrl('https://evil.example/\u0000x')).toBeNull();
    expect(sanitizeMarkdownUrl('https://example.com/ok')).toBe('https://example.com/ok');
    expect(sanitizeMarkdownUrl('#section-1')).toBe('#section-1');
  });
});
