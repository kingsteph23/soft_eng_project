/**
 * The one way the frontend talks to the backend. Every request:
 * - goes to the same address the page came from (/api/...), so the login cookie is sent;
 * - sends Django's CSRF token when it changes data;
 * - turns error responses into an ApiError with the status code and Django's message.
 */
import { needsCsrfToken, readCookie } from './csrf';

export class ApiError extends Error {
  readonly status: number;
  readonly data: unknown;

  constructor(status: number, data: unknown) {
    super(ApiError.messageFrom(status, data));
    this.status = status;
    this.data = data;
  }

  /** True while the backend endpoint is still a stub (HTTP 501). */
  get notImplemented(): boolean {
    return this.status === 501;
  }

  private static messageFrom(status: number, data: unknown): string {
    if (data && typeof data === 'object') {
      if ('detail' in data && typeof data.detail === 'string') return data.detail;
      // Field errors from Django REST Framework: { email: ["..."], password: ["..."] }
      const messages = Object.values(data)
        .flat()
        .filter((v) => typeof v === 'string');
      if (messages.length) return messages.join(' ');
    }
    return `Request failed (${status})`;
  }
}

type Method = 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE';

export async function api<T>(method: Method, path: string, body?: unknown): Promise<T> {
  const headers: Record<string, string> = { Accept: 'application/json' };
  if (body !== undefined) headers['Content-Type'] = 'application/json';
  if (needsCsrfToken(method)) {
    const token = readCookie(document.cookie, 'csrftoken');
    if (token) headers['X-CSRFToken'] = token;
  }

  const response = await fetch(`/api${path}`, {
    method,
    headers,
    credentials: 'same-origin',
    body: body === undefined ? undefined : JSON.stringify(body),
  });

  const text = await response.text();
  const data: unknown = text ? JSON.parse(text) : null;
  if (!response.ok) throw new ApiError(response.status, data);
  return data as T;
}
