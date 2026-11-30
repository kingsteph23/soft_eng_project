/**
 * TypeScript shapes of the backend's JSON. They mirror the Django serializers; the full,
 * always-current contract is at http://localhost:8000/api/docs/ while the backend runs.
 * Decimal numbers arrive as strings (e.g. "72.50"), which avoids rounding errors.
 */

export type PlanningMode = 'manual' | 'automatic';
export type MealType = 'breakfast' | 'lunch' | 'dinner' | 'snack' | 'other';

export interface User {
  id: number;
  email: string;
  /** Optional name shown in the app. Not unique; empty when not set. */
  display_name: string;
  /** YYYY-MM-DD, set at registration (18+ only). Empty only for admin accounts. */
  date_of_birth: string | null;
  timezone: string;
  /** Display preference only: the backend always stores kg and cm. */
  unit_system: 'imperial' | 'metric';
  planning_mode: PlanningMode;
  date_joined: string;
  is_staff: boolean;
  has_completed_survey: boolean;
}

/** From GET /api/allergens/ and GET /api/dietary-restrictions/ */
export interface ReferenceItem {
  id: number;
  code: string;
  name: string;
}

/** One kind of food in a meal and how many of it, e.g. Side 1-2. */
export interface MealGroup {
  /** main, protein, grain, vegetable, fruit, dairy, side, drink, snack or treat */
  group: string;
  min: number;
  max: number;
}

/** GET/PUT /api/survey/meal-structure/ */
export interface MealStructureInfo {
  is_custom: boolean;
  meal_structure: MealSlot[];
  group_choices: { value: string; label: string }[];
  default_groups: Record<string, MealGroup[]>;
  max_per_group: number;
}

export interface MealSlot {
  name: string;
  meal_type?: MealType;
  calories_min: number;
  calories_max: number;
  protein_g_min?: number;
  protein_g_max?: number;
  carbs_g_min?: number;
  carbs_g_max?: number;
  fat_g_min?: number;
  fat_g_max?: number;
  /** What the meal is made of; empty = the usual groups for its meal type. */
  groups?: MealGroup[];
}

export interface SurveyResponse {
  id?: number;
  created_at?: string;
  weight_change_importance: number;
  muscle_change_importance: number;
  daily_vitamins_importance: number;
  new_foods_importance: number;
  taste_importance: number;
  sex: 'female' | 'male' | 'unspecified';
  height_cm: string;
  weight_kg: string;
  activity_level: 'sedentary' | 'light' | 'moderate' | 'active' | 'very_active';
  /** Health rule: no weight-loss goals; pregnancy/lactation vitamin targets. */
  pregnant_or_breastfeeding: boolean;
  /** Allergen ids (ReferenceItem.id) */
  allergies: number[];
  /** Dietary restriction ids (ReferenceItem.id) */
  dietary_restrictions: number[];
  /** Food ids */
  avoided_ingredients: number[];
  favorite_foods: number[];
  available_foods: number[];
  meal_structure: MealSlot[];
  planning_mode: PlanningMode;
  /** Creates the weight-change goal (not stored on the survey). Health rules apply. */
  weight_direction?: 'lose' | 'maintain' | 'gain';
  /** kg per week for lose/gain; weight loss is capped at 0.9 kg (2 lb) per week. */
  weekly_rate_kg?: string | null;
}

/** A household measure, e.g. "1 cup, chopped" = 160 g. */
export interface FoodPortion {
  id?: number;
  description: string;
  gram_weight: string;
  position: number;
}

/** Nutrition values are per 100 g. */
export interface Food {
  id: number;
  source: 'usda' | 'custom';
  fdc_id: number | null;
  name: string;
  brand: string;
  category: string;
  calories_kcal: string | null;
  protein_g: string | null;
  carbs_g: string | null;
  fat_g: string | null;
  fiber_g: string | null;
  sugar_g: string | null;
  sodium_mg: string | null;
  is_archived: boolean;
  /** Search results only: other versions of the same food (each with its own numbers). */
  other_versions?: Food[];
}

/** GET /api/foods/{id}/: a food with its portions, ingredients and every nutrient. */
export interface FoodDetail extends Food {
  portions: FoodPortion[];
  /** USDA mixed dishes only, e.g. the bread in a sandwich. */
  ingredients: {
    ingredient_id: number | null;
    usda_code: string;
    description: string;
    gram_weight: string;
    position: number;
  }[];
  nutrients: { name: string; unit_name: string; amount: string }[];
}

/** POST /api/foods/ (UC8 custom ingredient). Values per 100 g. */
export type CustomFoodInput = Partial<Omit<Food, 'id' | 'source' | 'fdc_id' | 'is_archived'>> & {
  name: string;
  calories_kcal: string;
  portions?: FoodPortion[];
};

export interface RecipeIngredient {
  id?: number;
  food?: Food;
  /** The food's household measures (read-only). */
  food_portions?: FoodPortion[];
  food_id: number;
  /** For the whole recipe (all servings). */
  quantity_g: string;
  portion_id?: number | null;
  position: number;
}

/** UC8 custom meal / Recipe Database. is_shared = written by an administrator. */
export interface Recipe {
  id?: number;
  name: string;
  instructions: string;
  servings: number;
  prep_time_minutes: number | null;
  ingredients: RecipeIngredient[];
  /** Computed by the backend from the ingredients. */
  nutrition?: { total: Macros; per_serving: Macros };
  is_shared?: boolean;
  is_archived?: boolean;
  created_at?: string;
}

export interface MealItem {
  id?: number;
  food?: Food;
  /** The food's household measures (read-only), to show "1 cup" instead of grams. */
  food_portions?: FoodPortion[];
  food_id: number;
  /** Always grams, even when a portion was picked. */
  quantity_g: string;
  portion_id?: number | null;
  /** Set when the item was copied from a recipe. */
  from_recipe_id?: number | null;
  position: number;
  checked?: boolean;
  checked_at?: string | null;
}

export interface Meal {
  id?: number;
  /** 0 = Monday ... 6 = Sunday */
  day_of_week: number;
  position: number;
  meal_type: MealType;
  name: string;
  items: MealItem[];
}

export interface Macros {
  calories_kcal: number;
  protein_g: number;
  carbs_g: number;
  fat_g: number;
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
  /** Daily calories/protein: true when the user set their own target (UC12). */
  is_custom_target?: boolean;
  unit: string;
  importance: number;
  /** Weight-change goals only. */
  direction?: 'lose' | 'maintain' | 'gain' | '';
  /** kg per week, positive. Weight loss is capped at 0.9 kg (2 lb) per week. */
  weekly_rate_kg?: string | null;
  created_at?: string;
}

export interface GoalProgress {
  goal: Goal;
  value: string;
  percent_complete: string | null;
  /** The user's local date (YYYY-MM-DD). One progress value per goal per day. */
  date: string;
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
  /** UC12: the recommended target and the range the user may choose their own in. */
  calorie_target: TargetLimits;
  protein_target: TargetLimits;
  /** Why weight loss is not available (underweight, pregnancy), or null. */
  weight_loss_blocked_reason: string | null;
  /** Today's vitamins and minerals one by one, lowest percentage first. */
  vitamins: NutrientProgress[];
}

export interface NutrientProgress {
  nutrient_usda_id: number;
  name: string;
  unit: string;
  eaten: string;
  target: string;
  percent: string | null;
}

export interface TargetLimits {
  recommended: number | null;
  min: number | null;
  max: number | null;
}

export interface Rating {
  food_id: number | null;
  recipe_id: number | null;
  /** 1-5; 0 removes the rating. */
  stars: number;
}

/** GET /api/history/?days=7|30 */
export interface History {
  days: {
    date: string;
    logged: boolean;
    calories_kcal: string;
    protein_g: string;
    vitamins_percent: string | null;
  }[];
  logged_days: number;
  calorie_target: number | null;
  protein_target: number | null;
  vitamins: {
    nutrient_usda_id: number;
    name: string;
    unit: string;
    target: string;
    average_eaten: string;
    average_percent: string | null;
    days_below_half: number;
  }[];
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
