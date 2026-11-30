import { describe, expect, it } from 'vitest';

import {
  addDays,
  cmToFeetInches,
  feetInchesToCm,
  fromDisplayWeight,
  itemMacros,
  shortName,
  todayIn,
  toDisplayWeight,
  weekdayIndex,
} from './format';
import type { Food } from '../api/types';

describe('dates', () => {
  it('adds days across month and year ends', () => {
    expect(addDays('2026-11-30', 1)).toBe('2026-12-01');
    expect(addDays('2026-12-31', 1)).toBe('2027-01-01');
    expect(addDays('2026-03-01', -1)).toBe('2026-02-28');
  });

  it('numbers weekdays like the backend (0 = Monday)', () => {
    expect(weekdayIndex('2026-11-30')).toBe(0); // a Monday
    expect(weekdayIndex('2026-11-29')).toBe(6); // a Sunday
  });

  it("uses the user's timezone for today", () => {
    // 03:00 UTC on Nov 30 is still Nov 29 in New York.
    const now = new Date('2026-11-30T03:00:00Z');
    expect(todayIn('America/New_York', now)).toBe('2026-11-29');
    expect(todayIn('UTC', now)).toBe('2026-11-30');
  });
});

describe('units', () => {
  it('converts pounds to kg and back', () => {
    expect(fromDisplayWeight(200, 'imperial')).toBe('90.72');
    expect(fromDisplayWeight(80, 'metric')).toBe('80.00');
    expect(toDisplayWeight('90.72', 'imperial')).toBeCloseTo(200, 1);
  });

  it('converts height both ways', () => {
    expect(cmToFeetInches(180)).toEqual({ feet: 5, inches: 11 });
    expect(feetInchesToCm(5, 11)).toBeCloseTo(180.3, 1);
  });
});

describe('nutrition', () => {
  it('scales per-100 g values to the portion', () => {
    const chicken = { calories_kcal: '165', protein_g: '31', carbs_g: null, fat_g: '3.6' } as Food;
    expect(itemMacros(chicken, '200')).toEqual({
      calories_kcal: 330,
      protein_g: 62,
      carbs_g: 0,
      fat_g: 7.2,
    });
  });

  it('shortens long USDA names', () => {
    expect(shortName('Chicken, broilers or fryers, breast, meat only, cooked', 3)).toBe(
      'Chicken, broilers or fryers, breast…',
    );
    expect(shortName('Bananas, raw')).toBe('Bananas, raw');
  });
});

describe('shortName drops USDA survey codes', () => {
  it('removes NFS and NS as to', () => {
    expect(shortName('Hot chocolate / cocoa, NFS')).toBe('Hot chocolate / cocoa');
    expect(shortName('Broccoli, cooked, NS as to fat added in cooking')).toBe('Broccoli, cooked');
    expect(shortName("Pears, raw (Includes foods for USDA's Food Distribution Program)")).toBe(
      'Pears, raw',
    );
  });
});
