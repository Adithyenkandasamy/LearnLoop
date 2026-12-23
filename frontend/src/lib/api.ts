import type { ApiErrorEnvelope } from '@/types';

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? '/api/v1';

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly details?: Record<string, unknown>;

  constructor(status: number, code: string, message: string, details?: Record<string, unknown>) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

interface RefreshResult {
  token: string | null;
  unauthorized: boolean;
}

let accessToken: string | null = null;
let refreshPromise: Promise<RefreshResult> | null = null;
let onUnauthorizedHandler: (() => void) | null = null;

export function setAccessToken(token: string | null): void {
  accessToken = token;
}

export function getAccessToken(): string | null {
  return accessToken;
}

export function setUnauthorizedHandler(handler: (() => void) | null): void {
  onUnauthorizedHandler = handler;
}

function readCookie(name: string): string | null {
  if (typeof document === 'undefined') return null;
  const parts = document.cookie.split(';');
  for (const part of parts) {
    const trimmed = part.trim();
    if (trimmed.startsWith(`${name}=`)) {
      return decodeURIComponent(trimmed.slice(name.length + 1));
    }
  }
  return null;
}

const MUTATING_METHODS = new Set(['POST', 'PUT', 'PATCH', 'DELETE']);

function buildHeaders(method: string, customHeaders?: HeadersInit, hasBody?: boolean): Headers {
  const headers = new Headers(customHeaders);

  if (hasBody && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }
  if (!headers.has('Accept')) {
    headers.set('Accept', 'application/json');
  }
  if (accessToken) {
    headers.set('Authorization', `Bearer ${accessToken}`);
  }
  if (MUTATING_METHODS.has(method.toUpperCase())) {
    const csrfToken =
      readCookie('ll_csrf') ?? readCookie('csrf_token') ?? readCookie('XSRF-TOKEN');
    if (csrfToken && !headers.has('X-CSRF-Token')) {
      headers.set('X-CSRF-Token', csrfToken);
    }
  }
  return headers;
}

async function parseErrorResponse(response: Response): Promise<ApiError> {
  let payload: ApiErrorEnvelope | null = null;
  try {
    payload = (await response.json()) as ApiErrorEnvelope;
  } catch {
    payload = null;
  }

  const nested = payload?.error;
  const code = nested?.code ?? payload?.code ?? `HTTP_${response.status}`;
  const message =
    nested?.message ??
    payload?.message ??
    (response.statusText || 'Request failed. Please try again.');
  const details = nested?.details ?? payload?.details;
  return new ApiError(response.status, code, message, details);
}

async function rotateAccessTokenWithStatus(): Promise<RefreshResult> {
  if (!refreshPromise) {
    refreshPromise = (async (): Promise<RefreshResult> => {
      try {
        const res = await fetch(`${API_BASE_URL}/auth/refresh`, {
          method: 'POST',
          credentials: 'include',
          headers: buildHeaders('POST', undefined, false),
        });
        if (!res.ok) {
          if (res.status === 401 || res.status === 403) {
            accessToken = null;
            return { token: null, unauthorized: true };
          }
          return { token: null, unauthorized: false };
        }
        const data = (await res.json()) as { access_token?: string };
        const nextToken = data.access_token ?? null;
        if (!nextToken) {
          accessToken = null;
          return { token: null, unauthorized: true };
        }
        accessToken = nextToken;
        return { token: nextToken, unauthorized: false };
      } catch {
        return { token: null, unauthorized: false };
      } finally {
        refreshPromise = null;
      }
    })();
  }
  return refreshPromise;
}

async function rotateAccessToken(): Promise<string | null> {
  const result = await rotateAccessTokenWithStatus();
  return result.token;
}

export interface RequestOptions extends Omit<RequestInit, 'body'> {
  body?: unknown;
  skipAuthRefresh?: boolean;
  query?: Record<string, string | number | boolean | null | undefined>;
}

function resolveUrl(path: string, query?: RequestOptions['query']): string {
  const normalized = path.startsWith('http')
    ? path
    : `${API_BASE_URL}${path.startsWith('/') ? path : `/${path}`}`;
  if (!query) return normalized;

  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(query)) {
    if (value !== undefined && value !== null && value !== '') {
      params.set(key, String(value));
    }
  }
  const qs = params.toString();
  return qs ? `${normalized}?${qs}` : normalized;
}

export async function apiRequest<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { body, headers, method = 'GET', skipAuthRefresh = false, query, ...rest } = options;
  const isFormData = typeof FormData !== 'undefined' && body instanceof FormData;
  const serializedBody =
    body === undefined ? undefined : isFormData ? (body as BodyInit) : JSON.stringify(body);

  const url = resolveUrl(path, query);
  const execute = () =>
    fetch(url, {
      ...rest,
      method,
      credentials: 'include',
      headers: buildHeaders(method, headers, body !== undefined && !isFormData),
      body: serializedBody,
    });

  let response = await execute();

  if (
    response.status === 401 &&
    !skipAuthRefresh &&
    !path.includes('/auth/login') &&
    !path.includes('/auth/refresh') &&
    !path.includes('/auth/register')
  ) {
    const refreshed = await rotateAccessTokenWithStatus();
    if (refreshed.token) {
      response = await execute();
    } else if (refreshed.unauthorized && onUnauthorizedHandler) {
      onUnauthorizedHandler();
    }
  }

  if (!response.ok) {
    throw await parseErrorResponse(response);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  const contentType = response.headers.get('content-type') ?? '';
  if (contentType.includes('application/json')) {
    return (await response.json()) as T;
  }

  return (await response.text()) as T;
}

export const api = {
  get: <T>(path: string, options?: Omit<RequestOptions, 'method' | 'body'>) =>
    apiRequest<T>(path, { ...options, method: 'GET' }),
  post: <T>(path: string, body?: unknown, options?: Omit<RequestOptions, 'method' | 'body'>) =>
    apiRequest<T>(path, { ...options, method: 'POST', body }),
  put: <T>(path: string, body?: unknown, options?: Omit<RequestOptions, 'method' | 'body'>) =>
    apiRequest<T>(path, { ...options, method: 'PUT', body }),
  patch: <T>(path: string, body?: unknown, options?: Omit<RequestOptions, 'method' | 'body'>) =>
    apiRequest<T>(path, { ...options, method: 'PATCH', body }),
  delete: <T>(path: string, options?: Omit<RequestOptions, 'method' | 'body'>) =>
    apiRequest<T>(path, { ...options, method: 'DELETE' }),
};

export { API_BASE_URL, rotateAccessToken };
