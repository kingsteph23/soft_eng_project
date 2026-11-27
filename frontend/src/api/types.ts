/**
 * TypeScript shapes of the backend's JSON. They mirror the Django serializers; the full,
 * always-current contract is at http://localhost:8000/api/docs/ while the backend runs.
 * Decimal numbers arrive as strings (e.g. "72.50"), which avoids rounding errors.
 */

export type PlanningMode = 'manual' | 'automatic';

export interface User {
  id: number;
  email: string;
  first_name: string;
  timezone: string;
  planning_mode: PlanningMode;
  date_joined: string;
  is_staff: boolean;
  has_completed_survey: boolean;
}

export interface MealSlot {
  name: string;
  calories_min: number;
  calories_max: number;
  protein_g_min?: number;
  protein_g_max?: number;
  carbs_g_min?: number;
  carbs_g_max?: number;
  fat_g_min?: number;
  fat_g_max?: number;
}

export interface SurveyResponse {
  id?: number;
  created_at?: string;
  weight_change_importance: number;
  muscle_change_importance: number;
  daily_vitamins_importance: number;
  new_foods_importance: number;
  taste_importance: number;
  age: number;
  sex: 'female' | 'male' | 'unspecified';
  height_cm: string;
  weight_kg: string;
  activity_level: 'sedentary' | 'light' | 'moderate' | 'active' | 'very_active';
  allergies: string[];
  dietary_restrictions: string[];
  avoided_ingredients: string[];
  favorite_foods: string[];
  available_foods: string[];
  meal_structure: MealSlot[];
  planning_mode: PlanningMode;
}

/** Nutrition values are per 100 g. */
export interface Food {
  id: number;
  source: 'usda' | 'custom';
  fdc_id: number | null;
  name: string;
  category: string;
  calories_kcal: string | null;
  protein_g: string | null;
  carbs_g: string | null;
  fat_g: string | null;
  fiber_g: string | null;
  sugar_g: string | null;
  sodium_mg: string | null;
  default_serving_g: string;
}

export interface MealPresetItem {
  id?: number;
  food?: Food;
  food_id: number;
  quantity_g: string;
  position: number;
}

export interface MealPreset {
  id?: number;
  name: string;
  items: MealPresetItem[];
  created_at?: string;
}

export interface MealItem {
  id?: number;
  food?: Food;
  food_id: number;
  quantity_g: string;
  position: number;
  checked?: boolean;
  checked_at?: string | null;
}

export interface Meal {
  id?: number;
  /** 0 = Monday ... 6 = Sunday */
  day_of_week: number;
  position: number;
  name: string;
  items: MealItem[];
}

export interface NutritionTotals {
  calories_kcal: string;
  protein_g: string;
  carbs_g: string;
  fat_g: string;
}

export interface DayTotals {
  day_of_week: number;
  planned: NutritionTotals;
  eaten: NutritionTotals;
}

export interface MealPlan {
  id: number;
  week_start: string | null;
  is_preset: boolean;
  name: string;
  meals: Meal[];
  daily_totals: DayTotals[];
  updated_at: string;
}

export type GoalType =
  | 'weight_change'
  | 'muscle_change'
  | 'daily_vitamins'
  | 'new_foods'
  | 'taste'
  | 'daily_calories'
  | 'daily_protein';

export interface Goal {
  id?: number;
  goal_type: GoalType;
  horizon: 'daily' | 'long_term';
  target_value: string | null;
  unit: string;
  importance: number;
  created_at?: string;
}

export interface GoalProgress {
  goal: Goal;
  value: string;
  percent_complete: string | null;
  computed_at: string;
}

export interface WeightEntry {
  id?: number;
  weight_kg: string;
  recorded_at?: string;
}

export interface GoalsPage {
  daily_goals: GoalProgress[];
  long_term_goals: GoalProgress[];
  maintenance_calories_kcal: number | null;
  weight_history: WeightEntry[];
  random_benefit: { goal_type: GoalType; text: string; source_url: string } | null;
}

export interface CalendarData {
  account_created_on: string;
  days: { date: string; complete: boolean }[];
}

export interface Paginated<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}
