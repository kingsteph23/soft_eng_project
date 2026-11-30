/**
 * UC6 View Meal Plan, UC7 Edit Meal Plan, UC9 Log Eaten Food.
 * Every edit saves the whole week (PUT); check-offs are saved one item at a time.
 */
import { useState } from 'react';
import { Link } from 'react-router';

import { foodsApi, mealPlansApi, progressApi, recipesApi } from '../api/endpoints';
import type { Food, Meal, MealItem, MealPlan, MealType, Recipe } from '../api/types';
import { useAuth } from '../auth/AuthContext';
import { AmountInput } from '../components/AmountInput';
import { FoodDetails } from '../components/FoodDetails';
import { FoodPicker } from '../components/FoodPicker';
import { Stars, useRatings } from '../components/Ratings';
import { ErrorMessage, Loading, Macros, Modal, ProgressBar, useLoad } from '../components/ui';
import {
  DAY_NAMES,
  addDays,
  formatDate,
  itemMacros,
  num,
  round,
  shortName,
  sumMacros,
  todayIn,
  totalsToNumbers,
  weekdayIndex,
} from '../utils/format';
import { moveMeal, toPayload } from '../utils/plan';
import { isMeasure } from '../utils/portions';

export function MealPlanPage() {
  const { user } = useAuth();
  const tz = user?.timezone ?? 'America/New_York';
  const today = todayIn(tz);
  const [weekStart, setWeekStart] = useState(addDays(today, -weekdayIndex(today)));
  const [day, setDay] = useState(weekdayIndex(today));
  const [saving, setSaving] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);
  const [recipeFor, setRecipeFor] = useState<Meal | null>(null);
  const [presetsOpen, setPresetsOpen] = useState(false);
  const [details, setDetails] = useState<{ id: number; grams: string } | null>(null);

  const {
    data: plan,
    setData: setPlan,
    error,
    loading,
  } = useLoad(() => mealPlansApi.week(weekStart), [weekStart]);
  const { data: goals } = useLoad(() => progressApi.goalsPage(), []);
  const ratings = useRatings();
  const calorieTarget = num(
    goals?.daily_goals.find((g) => g.goal.goal_type === 'daily_calories')?.goal.target_value,
  );

  function changeWeek(start: string) {
    setWeekStart(start);
    setActionError(null);
  }

  async function save(next: MealPlan) {
    setPlan(next); // show the change at once
    setSaving(true);
    try {
      setPlan(await mealPlansApi.update(toPayload(next)));
      setActionError(null);
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Could not save.');
      setPlan(await mealPlansApi.week(weekStart));
    } finally {
      setSaving(false);
    }
  }

  function editMeal(mealId: number | undefined, change: (meal: Meal) => Meal) {
    if (!plan) return;
    void save({ ...plan, meals: plan.meals.map((m) => (m.id === mealId ? change(m) : m)) });
  }

  async function toggle(item: MealItem) {
    if (item.id === undefined) return;
    try {
      await mealPlansApi.setChecked(item.id, !item.checked);
      setPlan(await mealPlansApi.week(weekStart));
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Could not update.');
    }
  }

  async function generate() {
    if (!plan) return;
    const hasMeals = plan.meals.length > 0;
    if (
      hasMeals &&
      !window.confirm(
        'Replace this week with a new automatic plan? Days where you already checked off food are kept.',
      )
    ) {
      return;
    }
    setSaving(true);
    try {
      setPlan(await mealPlansApi.generate(plan.id));
      setActionError(null);
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Could not generate the plan.');
    } finally {
      setSaving(false);
    }
  }

  function addMeal() {
    if (!plan) return;
    const dayMeals = plan.meals.filter((m) => m.day_of_week === day);
    const meal: Meal = {
      day_of_week: day,
      position: dayMeals.length,
      meal_type: 'snack',
      name: `Meal ${dayMeals.length + 1}`,
      items: [],
    };
    void save({ ...plan, meals: [...plan.meals, meal] });
  }

  if (loading && !plan) return <Loading />;
  if (!plan) return <ErrorMessage error={error ?? 'Could not load the plan.'} />;

  const date = addDays(weekStart, day);
  const isFuture = date > today;
  const meals = plan.meals
    .filter((m) => m.day_of_week === day)
    .sort((a, b) => a.position - b.position);
  const totals = plan.daily_totals[day];
  const eaten = totals ? totalsToNumbers(totals.eaten) : ZERO;
  const planned = totals ? totalsToNumbers(totals.planned) : ZERO;
  const isThisWeek = weekStart === addDays(today, -weekdayIndex(today));

  return (
    <section>
      <div className="page-header">
        <div>
          <h1>Meal plan</h1>
          <p className="muted">
            Week of {formatDate(weekStart, { month: 'long', day: 'numeric' })} –{' '}
            {formatDate(addDays(weekStart, 6), { month: 'long', day: 'numeric', year: 'numeric' })}
            {saving && (
              <span className="chip" style={{ marginLeft: '0.5rem' }}>
                Saving…
              </span>
            )}
          </p>
        </div>
        <div className="row">
          <button
            type="button"
            className="secondary"
            onClick={() => changeWeek(addDays(weekStart, -7))}
          >
            ← Previous
          </button>
          {!isThisWeek && (
            <button
              type="button"
              className="secondary"
              onClick={() => {
                setWeekStart(addDays(today, -weekdayIndex(today)));
                setDay(weekdayIndex(today));
              }}
            >
              This week
            </button>
          )}
          <button
            type="button"
            className="secondary"
            onClick={() => changeWeek(addDays(weekStart, 7))}
          >
            Next →
          </button>
          <button type="button" className="secondary" onClick={() => void generate()}>
            Generate week
          </button>
          <button type="button" onClick={() => setPresetsOpen(true)}>
            Weekly presets
          </button>
        </div>
      </div>

      <div className="week-days" role="tablist">
        {DAY_NAMES.map((name, i) => {
          const d = addDays(weekStart, i);
          const kcal = num(plan.daily_totals[i]?.planned.calories_kcal);
          return (
            <button
              key={name}
              type="button"
              role="tab"
              aria-selected={i === day}
              className={`${i === day ? 'active' : ''}${d === today ? ' today' : ''}`}
              onClick={() => {
                setDay(i);
                setActionError(null);
              }}
            >
              <span>{name.slice(0, 3)}</span>
              <span className="sub">{formatDate(d, { month: 'short', day: 'numeric' })}</span>
              <span className="sub">{kcal ? `${round(kcal)} kcal` : '—'}</span>
            </button>
          );
        })}
      </div>

      <div className="grid-3" style={{ marginBottom: '1rem' }}>
        <div className="card tight stat">
          <span className="label">Planned for {DAY_NAMES[day]}</span>
          <span className="value">
            {round(planned.calories_kcal)} <span className="unit">kcal</span>
          </span>
          {calorieTarget > 0 && (
            <span className="muted small">Your target: {round(calorieTarget)} kcal</span>
          )}
        </div>
        <div className="card tight stat">
          <span className="label">Eaten (checked off)</span>
          <span className="value">
            {round(eaten.calories_kcal)} <span className="unit">kcal</span>
          </span>
          <ProgressBar value={eaten.calories_kcal} max={calorieTarget || planned.calories_kcal} />
        </div>
        <div className="card tight stat">
          <span className="label">Planned macros</span>
          <Macros macros={planned} />
          <span className="muted small">
            Eaten: P {round(eaten.protein_g)} g · C {round(eaten.carbs_g)} g · F{' '}
            {round(eaten.fat_g)} g
          </span>
        </div>
      </div>

      <ErrorMessage error={actionError} />
      {isFuture && (
        <p className="muted small">
          This day is in the future: you can plan it now and check foods off on the day.
        </p>
      )}

      <div className="stack">
        {plan.meals.length === 0 ? (
          <div className="card">
            <h2>Create a plan for this week</h2>
            <p className="muted">This week is empty. How do you want to start?</p>
            <div className="choice-grid">
              <button type="button" className="choice" onClick={() => void generate()}>
                <strong>Generate automatically</strong>
                <span className="muted small">
                  A full week from your goals, preferences and calorie target.
                </span>
              </button>
              <button type="button" className="choice" onClick={() => setPresetsOpen(true)}>
                <strong>Use a weekly preset</strong>
                <span className="muted small">Copy a week you saved before.</span>
              </button>
              <button type="button" className="choice" onClick={addMeal}>
                <strong>Start blank</strong>
                <span className="muted small">Add your own meals and foods, day by day.</span>
              </button>
            </div>
          </div>
        ) : (
          meals.length === 0 && (
            <div className="card empty">
              <p>No meals planned for {DAY_NAMES[day]}.</p>
              <button type="button" onClick={addMeal}>
                + Add a meal
              </button>
            </div>
          )
        )}
        {meals.map((meal, index) => (
          <MealCard
            key={meal.id ?? `new-${meal.position}`}
            meal={meal}
            canMoveUp={index > 0}
            canMoveDown={index < meals.length - 1}
            onMove={(direction) => void save(moveMeal(plan, meal, direction))}
            onShowFood={(item) =>
              item.food && setDetails({ id: item.food.id, grams: item.quantity_g })
            }
            ratings={ratings}
            canCheck={!isFuture}
            onToggle={toggle}
            onChange={(change) => editMeal(meal.id, change)}
            onRemove={() =>
              void save({ ...plan, meals: plan.meals.filter((m) => m.id !== meal.id) })
            }
            onInsertRecipe={() => setRecipeFor(meal)}
          />
        ))}
        {meals.length > 0 && (
          <div>
            <button type="button" className="secondary" onClick={addMeal}>
              + Add a meal to {DAY_NAMES[day]}
            </button>
          </div>
        )}
      </div>

      {details && (
        <FoodDetails id={details.id} grams={details.grams} onClose={() => setDetails(null)} />
      )}
      {recipeFor && (
        <InsertRecipe
          meal={recipeFor}
          onClose={() => setRecipeFor(null)}
          onInserted={(updated) => {
            setPlan(updated);
            setRecipeFor(null);
          }}
        />
      )}
      {presetsOpen && (
        <Presets
          plan={plan}
          onClose={() => setPresetsOpen(false)}
          onApplied={(updated) => {
            setPlan(updated);
            setPresetsOpen(false);
          }}
        />
      )}
    </section>
  );
}

const ZERO = { calories_kcal: 0, protein_g: 0, carbs_g: 0, fat_g: 0 };
const MEAL_TYPES: MealType[] = ['breakfast', 'lunch', 'dinner', 'snack', 'other'];

function MealCard({
  meal,
  canMoveUp,
  canMoveDown,
  onMove,
  onShowFood,
  ratings,
  canCheck,
  onToggle,
  onChange,
  onRemove,
  onInsertRecipe,
}: {
  meal: Meal;
  canMoveUp: boolean;
  canMoveDown: boolean;
  onMove: (direction: -1 | 1) => void;
  onShowFood: (item: MealItem) => void;
  ratings: ReturnType<typeof useRatings>;
  canCheck: boolean;
  onToggle: (item: MealItem) => void;
  onChange: (change: (meal: Meal) => Meal) => void;
  onRemove: () => void;
  onInsertRecipe: () => void;
}) {
  async function addFood(food: Food) {
    // Start with one household measure (e.g. "1 burrito") when the food has one, else 100 g.
    const detail = await foodsApi.get(food.id).catch(() => null);
    const measure = detail?.portions.find(isMeasure);
    onChange((m) => ({
      ...m,
      items: [
        ...m.items,
        {
          food,
          food_id: food.id,
          food_portions: detail?.portions ?? [],
          quantity_g: measure ? String(measure.gram_weight) : '100',
          portion_id: measure?.id ?? null,
          position: m.items.length,
        },
      ],
    }));
  }

  return (
    <div className="card meal-card">
      <div className="meal-head">
        <input
          key={meal.name}
          defaultValue={meal.name}
          aria-label="Meal name"
          style={{ margin: 0, maxWidth: 220, fontWeight: 600 }}
          onBlur={(e) => {
            const name = e.currentTarget.value.trim();
            if (name && name !== meal.name) onChange((m) => ({ ...m, name }));
          }}
        />
        <select
          value={meal.meal_type}
          aria-label="Meal type"
          style={{ margin: 0, width: 'auto' }}
          onChange={(e) => onChange((m) => ({ ...m, meal_type: e.target.value as MealType }))}
        >
          {MEAL_TYPES.map((t) => (
            <option key={t} value={t}>
              {t.charAt(0).toUpperCase() + t.slice(1)}
            </option>
          ))}
        </select>
        <span className="row" style={{ gap: '0.1rem' }}>
          <button
            type="button"
            className="ghost small"
            disabled={!canMoveUp}
            aria-label={`Move ${meal.name} up`}
            title="Move up"
            onClick={() => onMove(-1)}
          >
            ▲
          </button>
          <button
            type="button"
            className="ghost small"
            disabled={!canMoveDown}
            aria-label={`Move ${meal.name} down`}
            title="Move down"
            onClick={() => onMove(1)}
          >
            ▼
          </button>
        </span>
        <span className="grow" />
        <Macros macros={sumMacros(meal.items)} />
        <button
          type="button"
          className="ghost small"
          onClick={onRemove}
          aria-label={`Remove ${meal.name}`}
        >
          Remove meal
        </button>
      </div>
      {meal.items.length === 0 ? (
        <p className="empty small">No foods yet.</p>
      ) : (
        <ul className="meal-items">
          {meal.items.map((item, index) => (
            <li key={item.id ?? `new-${index}`} className={item.checked ? 'checked' : ''}>
              <input
                type="checkbox"
                className="check"
                checked={Boolean(item.checked)}
                disabled={!canCheck || item.id === undefined}
                title={canCheck ? 'I ate this' : 'You can check foods off on the day'}
                aria-label={`Ate ${item.food?.name}`}
                onChange={() => onToggle(item)}
              />
              <div>
                <button
                  type="button"
                  className="food-name link"
                  title={`${item.food?.name} (details)`}
                  onClick={() => onShowFood(item)}
                >
                  {shortName(item.food?.name ?? '')}
                  {item.from_recipe_id && (
                    <span className="chip" style={{ marginLeft: '0.4rem' }}>
                      recipe
                    </span>
                  )}
                </button>
                <div className="row" style={{ gap: '0.5rem' }}>
                  <Macros macros={itemMacros(item.food, item.quantity_g)} />
                  {item.food && (
                    <Stars
                      value={ratings.starsFor({ food_id: item.food.id })}
                      label={item.food.name}
                      onRate={(stars) => void ratings.rate({ food_id: item.food!.id }, stars)}
                    />
                  )}
                </div>
              </div>
              <AmountInput
                grams={item.quantity_g}
                portionId={item.portion_id}
                portions={item.food_portions}
                onChange={(grams, portionId) =>
                  onChange((m) => ({
                    ...m,
                    items: m.items.map((it, j) =>
                      j === index ? { ...it, quantity_g: grams, portion_id: portionId } : it,
                    ),
                  }))
                }
              />
              <button
                type="button"
                className="ghost"
                aria-label={`Remove ${item.food?.name}`}
                onClick={() =>
                  onChange((m) => ({ ...m, items: m.items.filter((_, j) => j !== index) }))
                }
              >
                ✕
              </button>
            </li>
          ))}
        </ul>
      )}
      <div className="meal-add row">
        <div className="grow">
          <FoodPicker placeholder="Add a food to this meal…" onPick={addFood} />
        </div>
        <button
          type="button"
          className="secondary"
          onClick={onInsertRecipe}
          disabled={meal.id === undefined}
        >
          Insert recipe
        </button>
      </div>
    </div>
  );
}

function InsertRecipe({
  meal,
  onClose,
  onInserted,
}: {
  meal: Meal;
  onClose: () => void;
  onInserted: (plan: MealPlan) => void;
}) {
  const { data: recipes, error, loading } = useLoad(() => recipesApi.list(), []);
  const [servings, setServings] = useState('1');
  const [failure, setFailure] = useState<string | null>(null);

  async function insert(recipe: Recipe) {
    if (meal.id === undefined || recipe.id === undefined) return;
    try {
      onInserted(await mealPlansApi.insertRecipe(meal.id, recipe.id, Number(servings) || 1));
    } catch (err) {
      setFailure(err instanceof Error ? err.message : 'Could not insert the recipe.');
    }
  }

  return (
    <Modal title={`Insert a recipe into ${meal.name}`} onClose={onClose}>
      <label>
        Servings
        <input
          type="number"
          min={0.25}
          step={0.25}
          value={servings}
          onChange={(e) => setServings(e.target.value)}
        />
      </label>
      <ErrorMessage error={error ?? failure} />
      {loading && <Loading />}
      {recipes && recipes.length === 0 && (
        <p className="muted">
          No recipes yet. <Link to="/foods">Create one in Foods &amp; Recipes</Link>.
        </p>
      )}
      <ul className="list">
        {recipes?.map((recipe) => (
          <li key={recipe.id} className="clickable" onClick={() => void insert(recipe)}>
            <div className="grow">
              <strong>{recipe.name}</strong>{' '}
              {recipe.is_shared ? (
                <span className="chip">shared</span>
              ) : (
                <span className="chip green">mine</span>
              )}
              {recipe.nutrition && (
                <div>
                  <Macros macros={recipe.nutrition.per_serving} />{' '}
                  <span className="muted small">per serving</span>
                </div>
              )}
            </div>
            <button type="button" className="small">
              Insert
            </button>
          </li>
        ))}
      </ul>
    </Modal>
  );
}

function Presets({
  plan,
  onClose,
  onApplied,
}: {
  plan: MealPlan;
  onClose: () => void;
  onApplied: (plan: MealPlan) => void;
}) {
  const { data: presets, reload, error } = useLoad(() => mealPlansApi.listWeeklyPresets(), []);
  const [name, setName] = useState('');
  const [message, setMessage] = useState<string | null>(null);

  async function saveCurrent() {
    if (!name.trim()) return;
    await mealPlansApi.saveWeeklyPreset(plan.id, name.trim());
    setName('');
    setMessage('Saved this week as a preset.');
    await reload();
  }

  async function apply(preset: MealPlan) {
    if (
      !window.confirm(
        `Replace this week's meals with "${preset.name}"? Days where you already checked off food are kept.`,
      )
    )
      return;
    onApplied(await mealPlansApi.applyWeeklyPreset(plan.id, preset.id));
  }

  return (
    <Modal title="Weekly presets" onClose={onClose}>
      <form
        className="row"
        onSubmit={(e) => {
          e.preventDefault();
          void saveCurrent();
        }}
      >
        <input
          className="grow"
          style={{ margin: 0, width: 'auto' }}
          placeholder="Name, e.g. Cutting week"
          value={name}
          onChange={(e) => setName(e.target.value)}
        />
        <button type="submit" disabled={!name.trim()}>
          Save this week
        </button>
      </form>
      {message && (
        <p className="status" style={{ marginTop: '0.75rem' }}>
          {message}
        </p>
      )}
      <ErrorMessage error={error} />
      <h3 style={{ marginTop: '1.25rem' }}>Saved presets</h3>
      {presets?.length === 0 && <p className="muted">No presets yet.</p>}
      <ul className="list">
        {presets?.map((preset) => {
          const kcal =
            preset.daily_totals.reduce((sum, d) => sum + num(d.planned.calories_kcal), 0) / 7;
          return (
            <li key={preset.id}>
              <div className="grow">
                <strong>{preset.name}</strong>
                <div className="muted small">
                  {preset.meals.length} meals · about {round(kcal)} kcal a day
                </div>
              </div>
              <button type="button" className="small" onClick={() => void apply(preset)}>
                Apply to this week
              </button>
            </li>
          );
        })}
      </ul>
    </Modal>
  );
}
