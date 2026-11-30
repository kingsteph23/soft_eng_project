/**
 * Formatting and conversions. The backend always stores metric (kg, cm, grams); the user's
 * unit_system setting only changes what is DISPLAYED and typed.
 */
import type { Food, MealItem, NutritionTotals, User } from '../api/types';

export type UnitSystem = User['unit_system'];

const KG_PER_LB = 0.45359237;
const CM_PER_IN = 2.54;

export function num(value: string | number | null | undefined): number {
  if (value === null || value === undefined || value === '') return 0;
  return typeof value === 'number' ? value : Number(value);
}

export function round(value: number, digits = 0): string {
  return value.toLocaleString(undefined, {
    minimumFractionDigits: 0,
    maximumFractionDigits: digits,
  });
}

// --- Weight and height --------------------------------------------------------------------

export function weightLabel(units: UnitSystem): string {
  return units === 'metric' ? 'kg' : 'lb';
}

/** kg (from the backend) -> number in the user's units. */
export function toDisplayWeight(kg: string | number, units: UnitSystem): number {
  return units === 'metric' ? num(kg) : num(kg) / KG_PER_LB;
}

/** number typed in the user's units -> kg string for the backend. */
export function fromDisplayWeight(value: number, units: UnitSystem): string {
  return (units === 'metric' ? value : value * KG_PER_LB).toFixed(2);
}

export function formatWeight(kg: string | number, units: UnitSystem): string {
  return `${round(toDisplayWeight(kg, units), 1)} ${weightLabel(units)}`;
}

export function cmToFeetInches(cm: number): { feet: number; inches: number } {
  const totalInches = cm / CM_PER_IN;
  const feet = Math.floor(totalInches / 12);
  return { feet, inches: Math.round(totalInches - feet * 12) };
}

export function feetInchesToCm(feet: number, inches: number): number {
  return (feet * 12 + inches) * CM_PER_IN;
}

// --- Nutrition ----------------------------------------------------------------------------

/** Nutrition of one meal item: food values are per 100 g. */
export function itemMacros(food: Food | undefined, grams: string | number) {
  const factor = num(grams) / 100;
  return {
    calories_kcal: num(food?.calories_kcal) * factor,
    protein_g: num(food?.protein_g) * factor,
    carbs_g: num(food?.carbs_g) * factor,
    fat_g: num(food?.fat_g) * factor,
  };
}

export function sumMacros(items: MealItem[]) {
  return items.reduce(
    (total, item) => {
      const m = itemMacros(item.food, item.quantity_g);
      return {
        calories_kcal: total.calories_kcal + m.calories_kcal,
        protein_g: total.protein_g + m.protein_g,
        carbs_g: total.carbs_g + m.carbs_g,
        fat_g: total.fat_g + m.fat_g,
      };
    },
    { calories_kcal: 0, protein_g: 0, carbs_g: 0, fat_g: 0 },
  );
}

export function totalsToNumbers(totals: NutritionTotals) {
  return {
    calories_kcal: num(totals.calories_kcal),
    protein_g: num(totals.protein_g),
    carbs_g: num(totals.carbs_g),
    fat_g: num(totals.fat_g),
  };
}

// --- Dates (always in the user's own timezone) -----------------------------------------------

/** Today's date in a timezone, as YYYY-MM-DD. */
export function todayIn(timeZone: string, now: Date = new Date()): string {
  return new Intl.DateTimeFormat('en-CA', { timeZone }).format(now);
}

/** A YYYY-MM-DD date as a UTC midnight timestamp (calendar dates carry no timezone). */
function utc(isoDate: string, plusDays = 0): Date {
  const [y = 1970, m = 1, d = 1] = isoDate.split('-').map(Number);
  return new Date(Date.UTC(y, m - 1, d + plusDays));
}

/** Adds days to a YYYY-MM-DD date. */
export function addDays(isoDate: string, days: number): string {
  const date = utc(isoDate, days);
  return date.toISOString().slice(0, 10);
}

/** 0 = Monday ... 6 = Sunday, like the backend. */
export function weekdayIndex(isoDate: string): number {
  return (utc(isoDate).getUTCDay() + 6) % 7;
}

export function formatDate(isoDate: string, options: Intl.DateTimeFormatOptions): string {
  return utc(isoDate).toLocaleDateString(undefined, {
    timeZone: 'UTC',
    ...options,
  });
}

export const DAY_NAMES = [
  'Monday',
  'Tuesday',
  'Wednesday',
  'Thursday',
  'Friday',
  'Saturday',
  'Sunday',
];

/**
 * USDA names are long and comma-separated; show the first parts in lists. USDA's survey codes
 * (NFS = not further specified, "NS as to ..." = not specified) and program notes are dropped.
 */
export function shortName(name: string, parts = 3): string {
  const clean = name
    .replace(/ ?\(Includes foods for USDA's Food Distribution Program\)/g, '')
    .replace(/, NS as to [^,]*/g, '')
    .replace(/, NFS(?=,|$)/g, '')
    .replace(/ NFS(?=,|$)/g, '');
  const pieces = clean.split(', ');
  return pieces.length > parts ? `${pieces.slice(0, parts).join(', ')}…` : clean;
}
