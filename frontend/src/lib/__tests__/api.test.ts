import { afterEach, describe, expect, it, vi } from 'vitest';
import { ApiError, api } from '../api';

describe('api client envelope and CSRF handling', () => {
  afterEach(() => {
    vi.restoreAllMocks();
    document.cookie = 'll_csrf=; expires=Thu, 01 Jan 1970 00:00:00 GMT; path=/';
  });

  it('unwraps nested backend error envelope { error: { code, message, details } }', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          error: {
            code: 'youtube_api_key_missing',
            message: 'YOUTUBE_API_KEY is not configured.',
            details: { provider: 'youtube' },
          },
        }),
        { status: 503, headers: { 'Content-Type': 'application/json' } },
      ),
    );

    await expect(api.post('/courses/preview', { url: 'https://youtu.be/abc' })).rejects.toMatchObject({
      name: 'ApiError',
      status: 503,
      code: 'youtube_api_key_missing',
      message: 'YOUTUBE_API_KEY is not configured.',
      details: { provider: 'youtube' },
    });
  });

  it('still handles flat error payloads gracefully', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      new Response(
        JSON.stringify({ code: 'rate_limited', message: 'Slow down.' }),
        { status: 429, headers: { 'Content-Type': 'application/json' } },
      ),
    );

    try {
      await api.get('/streaks/summary');
      expect.unreachable('Expected ApiError');
    } catch (err) {
      expect(err).toBeInstanceOf(ApiError);
      const apiErr = err as ApiError;
      expect(apiErr.code).toBe('rate_limited');
      expect(apiErr.message).toBe('Slow down.');
    }
  });

  it('sends X-CSRF-Token from ll_csrf cookie on mutating requests', async () => {
    document.cookie = 'll_csrf=test-csrf-value-123; path=/';
    const fetchSpy = vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      new Response(JSON.stringify({ ok: true }), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      }),
    );

    await api.post('/auth/logout', undefined, { skipAuthRefresh: true });
    const callInit = fetchSpy.mock.calls[0]?.[1];
    const headers = new Headers(callInit?.headers);
    expect(headers.get('X-CSRF-Token')).toBe('test-csrf-value-123');
  });
});
