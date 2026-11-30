/**
 * Household portions: show "1½ burritos" or "2 cups" instead of grams. Amounts are always stored
 * in grams; the portion is how they are shown and typed. Mirrors backend foods/naming.py.
 */
import type { FoodPortion } from '../api/types';

/** USDA portion names that are not something a person measures with. */
const NOT_A_MEASURE = ['not specified', 'guideline', 'as purchased', 'yield from', 'nlea serving'];
const FRACTIONS: Record<number, string> = { 0.25: '¼', 0.5: '½', 0.75: '¾' };
// Sizes are adjectives: "2 × large", not "2 larges".
const NO_PLURAL = new Set(['small', 'medium', 'large', 'extra', 'regular', 'mini', 'jumbo']);

export function isMeasure(portion: FoodPortion): boolean {
  const text = portion.description.toLowerCase();
  return Number(portion.gram_weight) > 0 && !NOT_A_MEASURE.some((word) => text.includes(word));
}

/** The household measure that describes `grams` most naturally, or null (then show grams). */
export function bestPortion(
  portions: FoodPortion[] | undefined,
  grams: number,
): FoodPortion | null {
  let best: FoodPortion | null = null;
  let bestScore = Infinity;
  for (const portion of portions ?? []) {
    if (!isMeasure(portion)) continue;
    const count = grams / Number(portion.gram_weight);
    if (count < 0.25 || count > 4) continue;
    let score = Math.abs(count - Math.round(count * 4) / 4) * 4;
    score += count >= 0.5 && count <= 3 ? 0 : 1;
    score += Math.abs(count - 1) * 0.1;
    if (score < bestScore) {
      best = portion;
      bestScore = score;
    }
  }
  return best;
}

/** 1.5 -> "1½", 0.25 -> "¼", 2 -> "2", 1.3 -> "1.3" */
export function formatCount(count: number): string {
  const quarter = Math.round(count * 4) / 4;
  if (Math.abs(quarter - count) > 0.04) return count.toFixed(1).replace(/\.0$/, '');
  const whole = Math.floor(quarter);
  const part = FRACTIONS[quarter - whole];
  if (!part) return String(whole);
  return whole ? `${whole}${part}` : part;
}

/** "1 cup, chopped" x 2 -> "2 cups, chopped"; "1 large" x 2 -> "2 × large". */
export function portionText(portion: FoodPortion, count: number): string {
  const description = portion.description.replace(/^1\s+/, '');
  const [first = '', ...rest] = description.split(/(?=[ ,(])/);
  const many = count > 1 && Math.abs(count - 1) > 0.04;
  let unit = first;
  if (many) {
    const word = first.toLowerCase();
    if (NO_PLURAL.has(word)) return `${formatCount(count)} × ${description}`;
    if (!/s$/.test(word)) unit = /(ch|sh|x)$/.test(word) ? `${first}es` : `${first}s`;
  }
  return `${formatCount(count)} ${unit}${rest.join('')}`;
}

/**
 * How to show an amount: in the chosen portion if it describes it, otherwise the best one,
 * otherwise grams. Always ends with the grams in brackets when a portion is used.
 */
export function formatAmount(
  grams: number,
  portions: FoodPortion[] | undefined,
  chosenId?: number | null,
): string {
  // chosenId null = the user chose grams; undefined = no choice yet (use the best measure).
  const chosen = portions?.find((p) => p.id === chosenId && isMeasure(p));
  const portion = chosen ?? (chosenId === null ? null : bestPortion(portions, grams));
  if (!portion) return `${Math.round(grams)} g`;
  return `${portionText(portion, grams / Number(portion.gram_weight))} (${Math.round(grams)} g)`;
}
