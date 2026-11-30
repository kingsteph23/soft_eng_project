/** Meal plan helpers shared by the meal plan page (and tested in plan.test.ts). */
import type { Meal, MealPlan } from '../api/types';

/** The PUT body: items refer to foods by id; ids of existing items keep their check-offs. */
export function toPayload(plan: MealPlan): MealPlan {
  return {
    ...plan,
    meals: plan.meals.map((meal, mealIndex) => ({
      ...meal,
      position: meal.position ?? mealIndex,
      items: meal.items.map((item, i) => ({
        id: item.id,
        food_id: item.food_id ?? item.food?.id,
        quantity_g: item.quantity_g,
        portion_id: item.portion_id ?? null,
        from_recipe_id: item.from_recipe_id ?? null,
        position: i,
      })),
    })),
  };
}

/**
 * UC7 reorder meals: move one meal up (-1) or down (+1) within its day. Returns the plan with
 * the day's meals renumbered 0, 1, 2... so the order is saved.
 */
export function moveMeal(plan: MealPlan, meal: Meal, direction: -1 | 1): MealPlan {
  const day = plan.meals
    .filter((m) => m.day_of_week === meal.day_of_week)
    .sort((a, b) => a.position - b.position);
  const from = day.indexOf(meal);
  const to = from + direction;
  if (from < 0 || to < 0 || to >= day.length) return plan;
  const reordered = [...day];
  [reordered[from], reordered[to]] = [reordered[to]!, reordered[from]!];
  const position = new Map(reordered.map((m, i) => [m, i]));
  return {
    ...plan,
    meals: plan.meals.map((m) => (position.has(m) ? { ...m, position: position.get(m)! } : m)),
  };
}
