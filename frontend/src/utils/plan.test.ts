import { describe, expect, it } from 'vitest';

import type { Meal, MealPlan } from '../api/types';
import { moveMeal, toPayload } from './plan';

function meal(name: string, day: number, position: number, extra: Partial<Meal> = {}): Meal {
  return {
    id: position + day * 10,
    name,
    day_of_week: day,
    position,
    meal_type: 'other',
    items: [],
    ...extra,
  };
}

function plan(meals: Meal[]): MealPlan {
  return {
    id: 1,
    week_start: '2026-11-30',
    is_preset: false,
    name: '',
    meals,
    daily_totals: [],
    updated_at: '',
  };
}

describe('toPayload (UC7 save format)', () => {
  it('sends food ids and keeps item ids, so check-offs survive an edit', () => {
    const food = { id: 7 } as Meal['items'][number]['food'];
    const body = toPayload(
      plan([
        meal('Lunch', 0, 0, {
          items: [
            {
              id: 99,
              food,
              food_id: undefined as never,
              quantity_g: '150',
              position: 3,
              checked: true,
            },
          ],
        }),
      ]),
    );
    expect(body.meals[0]!.items[0]).toEqual({
      id: 99,
      food_id: 7,
      quantity_g: '150',
      portion_id: null,
      from_recipe_id: null,
      position: 0,
    });
  });
});

describe('moveMeal (UC7 reorder meals)', () => {
  const breakfast = meal('Breakfast', 0, 0);
  const lunch = meal('Lunch', 0, 1);
  const dinner = meal('Dinner', 0, 2);
  const tuesday = meal('Tuesday lunch', 1, 0);
  const week = plan([breakfast, lunch, dinner, tuesday]);

  const order = (p: MealPlan, day = 0) =>
    p.meals
      .filter((m) => m.day_of_week === day)
      .sort((a, b) => a.position - b.position)
      .map((m) => m.name);

  it('moves a meal up or down within its day', () => {
    expect(order(moveMeal(week, dinner, -1))).toEqual(['Breakfast', 'Dinner', 'Lunch']);
    expect(order(moveMeal(week, breakfast, 1))).toEqual(['Lunch', 'Breakfast', 'Dinner']);
  });

  it('does nothing at the ends and never touches other days', () => {
    expect(moveMeal(week, breakfast, -1)).toBe(week);
    expect(moveMeal(week, dinner, 1)).toBe(week);
    expect(order(moveMeal(week, lunch, 1), 1)).toEqual(['Tuesday lunch']);
  });
});
