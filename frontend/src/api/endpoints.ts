/**
 * Every backend endpoint, as a typed function. Pages call these, never fetch() directly.
 * Endpoints marked "stub" answer 501 until their use case is built on the backend.
 */
import { api } from './client';
import type {
  CalendarData,
  CustomFoodInput,
  Food,
  FoodDetail,
  Goal,
  GoalsPage,
  MealItem,
  MealPlan,
  Paginated,
  Recipe,
  ReferenceItem,
  SurveyResponse,
  User,
  WeightEntry,
} from './types';

export const authApi = {
  csrf: () => api<null>('GET', '/auth/csrf/'),
  /** UC1 Register */
  register: (email: string, password: string, dateOfBirth: string, timezone: string) =>
    api<User>('POST', '/auth/register/', {
      email,
      password,
      date_of_birth: dateOfBirth,
      timezone,
    }),
  /** UC2 Log In */
  login: (email: string, password: string) =>
    api<User>('POST', '/auth/login/', { email, password }),
  logout: () => api<null>('POST', '/auth/logout/'),
  me: () => api<User>('GET', '/auth/me/'),
  /** Deletes the account and ALL of the user's data. Cannot be undone. */
  deleteAccount: (password: string) => api<null>('POST', '/auth/delete-account/', { password }),
  updateMe: (changes: Partial<Pick<User, 'display_name' | 'timezone' | 'unit_system'>>) =>
    api<User>('PATCH', '/auth/me/', changes),
};

export const surveyApi = {
  /** stub: UC4 current answers */
  current: () => api<SurveyResponse>('GET', '/survey/'),
  /** stub: UC4 Take Dietary Survey (+ UC3 Select Planning Mode) */
  submit: (answers: SurveyResponse) => api<SurveyResponse>('POST', '/survey/', answers),
};

export const foodsApi = {
  /** stub: browse/search the food database */
  search: (search: string, source?: 'usda' | 'custom') =>
    api<Paginated<Food>>(
      'GET',
      `/foods/?${new URLSearchParams({ search, ...(source ? { source } : {}) })}`,
    ),
  /** stub: one food with its portions, ingredients and nutrients */
  get: (id: number) => api<FoodDetail>('GET', `/foods/${id}/`),
  /** stub: UC8 custom ingredient */
  createCustom: (food: CustomFoodInput) => api<Food>('POST', '/foods/', food),
  /** stub: archive (hide) one of your custom foods */
  archiveCustom: (id: number) => api<null>('DELETE', `/foods/${id}/`),
  /** Working: allergens to choose from in the survey */
  allergens: () => api<ReferenceItem[]>('GET', '/allergens/'),
  /** Working: dietary restrictions to choose from in the survey */
  dietaryRestrictions: () => api<ReferenceItem[]>('GET', '/dietary-restrictions/'),
};

export const recipesApi = {
  /** stub: Recipe Database (shared recipes plus your own) */
  list: (search = '') => api<Recipe[]>('GET', `/recipes/?${new URLSearchParams({ search })}`),
  /** stub */
  get: (id: number) => api<Recipe>('GET', `/recipes/${id}/`),
  /** stub: UC8 custom meal */
  create: (recipe: Recipe) => api<Recipe>('POST', '/recipes/', recipe),
  update: (id: number, recipe: Recipe) => api<Recipe>('PUT', `/recipes/${id}/`, recipe),
  archive: (id: number) => api<null>('DELETE', `/recipes/${id}/`),
};

export const mealPlansApi = {
  /** stub: UC6 View Meal Plan. weekStart = Monday, YYYY-MM-DD (default: this week) */
  week: (weekStart?: string) =>
    api<MealPlan>('GET', `/meal-plans/week/${weekStart ? `?week_start=${weekStart}` : ''}`),
  /** stub: UC7 Edit Meal Plan */
  update: (plan: MealPlan) => api<MealPlan>('PUT', `/meal-plans/${plan.id}/`, plan),
  /** stub: UC7 insert a saved weekly plan */
  applyWeeklyPreset: (planId: number, weeklyPresetId: number) =>
    api<MealPlan>('POST', `/meal-plans/${planId}/apply-preset/`, {
      weekly_preset_id: weeklyPresetId,
    }),
  /** stub: UC7 insert a saved custom meal (recipe) into a meal slot */
  insertRecipe: (mealId: number, recipeId: number, servings = 1) =>
    api<MealPlan>('POST', `/meals/${mealId}/insert-recipe/`, {
      recipe_id: recipeId,
      servings,
    }),
  /** stub */
  listWeeklyPresets: () => api<MealPlan[]>('GET', '/weekly-presets/'),
  saveWeeklyPreset: (planId: number, name: string) =>
    api<MealPlan>('POST', '/weekly-presets/', { plan_id: planId, name }),
  /** stub: UC9 Log Eaten Food */
  setChecked: (itemId: number, checked: boolean) =>
    api<MealItem>('POST', `/meal-items/${itemId}/check/`, { checked }),
};

export const progressApi = {
  /** stub: UC10 View Goals and Progress */
  goalsPage: () => api<GoalsPage>('GET', '/goals/'),
  /** stub: UC12 Update Goals */
  updateGoals: (goals: Goal[]) => api<Goal[]>('PUT', '/goals/', { goals }),
  /** stub: UC14 */
  weights: () => api<WeightEntry[]>('GET', '/weights/'),
  recordWeight: (weightKg: string) =>
    api<WeightEntry>('POST', '/weights/', { weight_kg: weightKg }),
  /** stub: UC11 View Progress Calendar */
  calendar: (start?: string, end?: string) =>
    api<CalendarData>(
      'GET',
      `/calendar/?${new URLSearchParams({ ...(start ? { start } : {}), ...(end ? { end } : {}) })}`,
    ),
};
