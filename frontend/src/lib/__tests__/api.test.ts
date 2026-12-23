import { afterEach, describe, expect, it, vi } from 'vitest';
import { ApiError, api, getAccessToken, setAccessToken, setUnauthorizedHandler } from '../api';

describe('api client envelope and CSRF handling', () => {
  afterEach(() => {
    vi.restoreAllMocks();
    setAccessToken(null);
    setUnauthorizedHandler(null);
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

  it('does not wipe token or trigger unauthorized handler on transient 5xx during refresh', async () => {
    setAccessToken('valid-48h-token');
    const onUnauthorized = vi.fn();
    setUnauthorizedHandler(onUnauthorized);

    vi.spyOn(globalThis, 'fetch')
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ code: 'token_expired', message: 'Expired' }), {
          status: 401,
          headers: { 'Content-Type': 'application/json' },
        }),
      )
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ code: 'server_error', message: 'Upstream down' }), {
          status: 503,
          headers: { 'Content-Type': 'application/json' },
        }),
      );

    await expect(api.get('/profile')).rejects.toMatchObject({ status: 401 });
    expect(onUnauthorized).not.toHaveBeenCalled();
    expect(getAccessToken()).toBe('valid-48h-token');
  });

  it('does not wipe token or trigger unauthorized handler on network error during refresh', async () => {
    setAccessToken('valid-48h-token');
    const onUnauthorized = vi.fn();
    setUnauthorizedHandler(onUnauthorized);

    vi.spyOn(globalThis, 'fetch')
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ code: 'token_expired', message: 'Expired' }), {
          status: 401,
          headers: { 'Content-Type': 'application/json' },
        }),
      )
      .mockRejectedValueOnce(new TypeError('Failed to fetch'));

    await expect(api.get('/profile')).rejects.toMatchObject({ status: 401 });
    expect(onUnauthorized).not.toHaveBeenCalled();
    expect(getAccessToken()).toBe('valid-48h-token');
  });

  it('clears token and invokes unauthorized handler when refresh returns 401', async () => {
    setAccessToken('expired-token');
    const onUnauthorized = vi.fn();
    setUnauthorizedHandler(onUnauthorized);

    vi.spyOn(globalThis, 'fetch')
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ code: 'token_expired', message: 'Expired' }), {
          status: 401,
          headers: { 'Content-Type': 'application/json' },
        }),
      )
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ code: 'invalid_refresh_token', message: 'Invalid' }), {
          status: 401,
          headers: { 'Content-Type': 'application/json' },
        }),
      );

    await expect(api.get('/profile')).rejects.toMatchObject({ status: 401 });
    expect(onUnauthorized).toHaveBeenCalledTimes(1);
    expect(getAccessToken()).toBeNull();
  });

  it('retries request with new token when refresh succeeds on 401', async () => {
    setAccessToken('old-token');
    const onUnauthorized = vi.fn();
    setUnauthorizedHandler(onUnauthorized);

    const fetchSpy = vi
      .spyOn(globalThis, 'fetch')
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ code: 'token_expired', message: 'Expired' }), {
          status: 401,
          headers: { 'Content-Type': 'application/json' },
        }),
      )
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ access_token: 'fresh-48h-token' }), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        }),
      )
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ id: 'u1' }), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        }),
      );

    const result = await api.get<{ id: string }>('/profile');
    expect(result).toEqual({ id: 'u1' });
    expect(getAccessToken()).toBe('fresh-48h-token');
    expect(onUnauthorized).not.toHaveBeenCalled();

    const retryHeaders = new Headers(fetchSpy.mock.calls[2]?.[1]?.headers);
    expect(retryHeaders.get('Authorization')).toBe('Bearer fresh-48h-token');
  });
});
