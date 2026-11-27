/**
 * Health messages and rules shown in the app. Keep these in step with backend/common/health.py,
 * which is the source of truth (the backend enforces every rule; the frontend only explains them).
 */

export const MINIMUM_AGE = 18;

export const NOT_MEDICAL_ADVICE =
  'This app gives general nutrition information, not medical advice. Talk to a healthcare ' +
  'provider before changing your diet, especially if you have a medical condition.';

export const ALLERGEN_DISCLAIMER =
  'Allergen and diet filtering is best effort: generic foods do not list allergens. Always ' +
  'check ingredients yourself.';

/** The latest date of birth that is 18 or older today, as YYYY-MM-DD (for date inputs). */
export function latestAdultBirthDate(today: Date = new Date()): string {
  const year = today.getFullYear() - MINIMUM_AGE;
  const month = String(today.getMonth() + 1).padStart(2, '0');
  const day = String(today.getDate()).padStart(2, '0');
  // Feb 29 has no match in most years; the browser's date input clamps it.
  return `${year}-${month}-${day}`;
}
