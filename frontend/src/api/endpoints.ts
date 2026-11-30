/**
 * Every backend endpoint, as a typed function. Pages call these, never fetch() directly.
 *
 */
import { api } from './client';
import type {
  CalendarData,
  CustomFoodInput,
  Food,
  FoodDetail,
  Goal,
  GoalsPage,
  History,
  MealItem,
  MealPlan,
  MealSlot,
  MealStructureInfo,
  Paginated,
  Rating,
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
  /** Needs the current password; you stay signed in. */
  changePassword: (currentPassword: string, newPassword: string) =>
    api<null>('POST', '/auth/change-password/', {
      current_password: currentPassword,
      new_password: newPassword,
    }),
  /** Needs the current password. */
  changeEmail: (currentPassword: string, newEmail: string) =>
    api<User>('POST', '/auth/change-email/', {
      current_password: currentPassword,
      new_email: newEmail,
    }),
  /** Emails a reset link (the answer is the same whether or not the email has an account). */
  requestPasswordReset: (email: string) => api<null>('POST', '/auth/password-reset/', { email }),
  confirmPasswordReset: (uid: string, token: string, newPassword: string) =>
    api<null>('POST', '/auth/password-reset/confirm/', { uid, token, new_password: newPassword }),
  updateMe: (changes: Partial<Pick<User, 'display_name' | 'timezone' | 'unit_system'>>) =>
    api<User>('PATCH', '/auth/me/', changes),
};

export const surveyApi = {
  /** UC4 current answers */
  current: () => api<SurveyResponse>('GET', '/survey/'),
  /** UC4 Take Dietary Survey (+ UC3 Select Planning Mode) */
  submit: (answers: SurveyResponse) => api<SurveyResponse>('POST', '/survey/', answers),
  /** Meal structure (yours, or the standard day) and the food groups to choose from */
  mealStructure: () => api<MealStructureInfo>('GET', '/survey/meal-structure/'),
  /** Change the meal structure without retaking the survey; [] = standard day */
  saveMealStructure: (mealStructure: MealSlot[]) =>
    api<MealStructureInfo>('PUT', '/survey/meal-structure/', { meal_structure: mealStructure }),
};

export const foodsApi = {
  /** browse/search the food database */
  search: (search: string, source?: 'usda' | 'custom') =>
    api<Paginated<Food>>(
      'GET',
      `/foods/?${new URLSearchParams({ search, ...(source ? { source } : {}) })}`,
    ),
  /** one food with its portions, ingredients and nutrients */
  get: (id: number) => api<FoodDetail>('GET', `/foods/${id}/`),
  /** UC8 custom ingredient */
  createCustom: (food: CustomFoodInput) => api<Food>('POST', '/foods/', food),
  updateCustom: (id: number, food: CustomFoodInput) => api<Food>('PUT', `/foods/${id}/`, food),
  /** archive (hide) one of your custom foods */
  archiveCustom: (id: number) => api<null>('DELETE', `/foods/${id}/`),
  /** Working: allergens to choose from in the survey */
  allergens: () => api<ReferenceItem[]>('GET', '/allergens/'),
  /** Working: dietary restrictions to choose from in the survey */
  dietaryRestrictions: () => api<ReferenceItem[]>('GET', '/dietary-restrictions/'),
};

export const ratingsApi = {
  /** Your star ratings (automatic plans learn your taste from them). */
  list: () => api<Rating[]>('GET', '/ratings/'),
  /** 1-5 stars for a food or recipe; 0 removes the rating. */
  rate: (target: { food_id?: number; recipe_id?: number }, stars: number) =>
    api<Rating>('PUT', '/ratings/', { ...target, stars }),
};

export const recipesApi = {
  /** Recipe Database (shared recipes plus your own) */
  list: (search = '') => api<Recipe[]>('GET', `/recipes/?${new URLSearchParams({ search })}`),
  get: (id: number) => api<Recipe>('GET', `/recipes/${id}/`),
  /** UC8 custom meal */
  create: (recipe: Recipe) => api<Recipe>('POST', '/recipes/', recipe),
  update: (id: number, recipe: Recipe) => api<Recipe>('PUT', `/recipes/${id}/`, recipe),
  archive: (id: number) => api<null>('DELETE', `/recipes/${id}/`),
};

export const mealPlansApi = {
  /** UC6 View Meal Plan. weekStart = Monday, YYYY-MM-DD (default: this week) */
  week: (weekStart?: string) =>
    api<MealPlan>('GET', `/meal-plans/week/${weekStart ? `?week_start=${weekStart}` : ''}`),
  /** UC7 Edit Meal Plan */
  update: (plan: MealPlan) => api<MealPlan>('PUT', `/meal-plans/${plan.id}/`, plan),
  /** New Plan: fill this week automatically (days with checked-off food are kept) */
  generate: (planId: number) => api<MealPlan>('POST', `/meal-plans/${planId}/generate/`),
  /** UC7 insert a saved weekly plan */
  applyWeeklyPreset: (planId: number, weeklyPresetId: number) =>
    api<MealPlan>('POST', `/meal-plans/${planId}/apply-preset/`, {
      weekly_preset_id: weeklyPresetId,
    }),
  /** UC7 insert a saved custom meal (recipe) into a meal slot */
  insertRecipe: (mealId: number, recipeId: number, servings = 1) =>
    api<MealPlan>('POST', `/meals/${mealId}/insert-recipe/`, {
      recipe_id: recipeId,
      servings,
    }),
  listWeeklyPresets: () => api<MealPlan[]>('GET', '/weekly-presets/'),
  saveWeeklyPreset: (planId: number, name: string) =>
    api<MealPlan>('POST', '/weekly-presets/', { plan_id: planId, name }),
  /** UC9 Log Eaten Food */
  setChecked: (itemId: number, checked: boolean) =>
    api<MealItem>('POST', `/meal-items/${itemId}/check/`, { checked }),
};

export const progressApi = {
  /** UC10 View Goals and Progress */
  goalsPage: () => api<GoalsPage>('GET', '/goals/'),
  /** UC12 Update Goals */
  updateGoals: (goals: Goal[]) => api<Goal[]>('PUT', '/goals/', { goals }),
  /** UC14 */
  weights: () => api<WeightEntry[]>('GET', '/weights/'),
  /** recordedAt: ISO date-time; default now (UC14 "date of entry") */
  recordWeight: (weightKg: string, recordedAt?: string) =>
    api<WeightEntry>('POST', '/weights/', {
      weight_kg: weightKg,
      ...(recordedAt ? { recorded_at: recordedAt } : {}),
    }),
  /** Goals over time: daily calories, protein, vitamins; each nutrient's average */
  history: (days: 7 | 30) => api<History>('GET', `/history/?days=${days}`),
  /** UC11 View Progress Calendar */
  calendar: (start?: string, end?: string) =>
    api<CalendarData>(
      'GET',
      `/calendar/?${new URLSearchParams({ ...(start ? { start } : {}), ...(end ? { end } : {}) })}`,
    ),
};
