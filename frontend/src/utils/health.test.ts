import { describe, expect, it } from 'vitest';

import { latestAdultBirthDate } from './health';

describe('latestAdultBirthDate', () => {
  it('is exactly 18 years before today', () => {
    expect(latestAdultBirthDate(new Date(2026, 10, 27))).toBe('2008-11-27');
  });
});
