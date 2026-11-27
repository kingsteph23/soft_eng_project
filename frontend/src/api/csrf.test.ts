import { describe, expect, it } from 'vitest';

import { needsCsrfToken, readCookie } from './csrf';

describe('readCookie', () => {
  it('finds a cookie among several', () => {
    expect(readCookie('sessionid=abc; csrftoken=XyZ123; theme=dark', 'csrftoken')).toBe('XyZ123');
  });

  it('returns null when the cookie is missing', () => {
    expect(readCookie('sessionid=abc', 'csrftoken')).toBeNull();
  });
});

describe('needsCsrfToken', () => {
  it('is required only for requests that change data', () => {
    expect(needsCsrfToken('get')).toBe(false);
    expect(needsCsrfToken('POST')).toBe(true);
    expect(needsCsrfToken('delete')).toBe(true);
  });
});
