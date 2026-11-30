/** UC4 Take Dietary Survey, including UC3 Select Planning Mode. Four short steps. */
import { useEffect, useMemo, useState } from 'react';
import type { FormEvent, ReactNode } from 'react';
import { useNavigate } from 'react-router';

import { ApiError } from '../api/client';
import { foodsApi, surveyApi } from '../api/endpoints';
import type { Food, MealSlot, ReferenceItem, SurveyResponse } from '../api/types';
import { useAuth } from '../auth/AuthContext';
import { FoodPicker } from '../components/FoodPicker';
import { ErrorMessage, Loading } from '../components/ui';
import {
  cmToFeetInches,
  feetInchesToCm,
  fromDisplayWeight,
  num,
  round,
  shortName,
  toDisplayWeight,
  weightLabel,
} from '../utils/format';
import { ALLERGEN_DISCLAIMER } from '../utils/health';

type Answers = Omit<SurveyResponse, 'avoided_ingredients' | 'favorite_foods' | 'available_foods'>;
type FoodLists = Record<'avoided_ingredients' | 'favorite_foods' | 'available_foods', Food[]>;

const STEPS = ['About you', 'Your goals', 'Food preferences', 'Your meals'];

const IMPORTANCES: { key: keyof Answers; label: string; hint: string }[] = [
  { key: 'weight_change_importance', label: 'Weight change', hint: 'Lose, keep or gain weight' },
  { key: 'muscle_change_importance', label: 'Muscle', hint: 'More protein (1.4 g/kg at 3+)' },
  {
    key: 'daily_vitamins_importance',
    label: 'Daily vitamins',
    hint: 'Vitamin and mineral targets',
  },
  { key: 'new_foods_importance', label: 'Trying new foods', hint: 'More variety in your plan' },
  { key: 'taste_importance', label: 'Taste', hint: 'More of your favorite foods' },
];

/** Suggested paces: a 250 or 500 kcal daily deficit/surplus (stored as kg per week,
 * 7,700 kcal per kg). Users can set their own calorie target later, on the Goals page. */
const PACES = [
  { kcal: 250, rate: '0.23', label: 'Gentle' },
  { kcal: 500, rate: '0.45', label: 'Standard' },
];

const DEFAULT_SLOTS: MealSlot[] = [
  { name: 'Breakfast', meal_type: 'breakfast', calories_min: 400, calories_max: 600 },
  { name: 'Lunch', meal_type: 'lunch', calories_min: 500, calories_max: 800 },
  { name: 'Dinner', meal_type: 'dinner', calories_min: 500, calories_max: 800 },
  { name: 'Snack', meal_type: 'snack', calories_min: 100, calories_max: 300 },
];

const EMPTY: Answers = {
  weight_change_importance: 3,
  muscle_change_importance: 2,
  daily_vitamins_importance: 2,
  new_foods_importance: 2,
  taste_importance: 3,
  sex: 'unspecified',
  height_cm: '170',
  weight_kg: '75',
  activity_level: 'light',
  pregnant_or_breastfeeding: false,
  allergies: [],
  dietary_restrictions: [],
  meal_structure: [],
  planning_mode: 'automatic',
  weight_direction: 'maintain',
  weekly_rate_kg: null,
};

function rateLabel(kg: string, units: 'imperial' | 'metric') {
  return units === 'metric' ? `${kg} kg` : `${round(num(kg) / 0.45359237, 1)} lb`;
}

const MACROS = [
  ['protein_g', 'Protein'],
  ['carbs_g', 'Carbs'],
  ['fat_g', 'Fat'],
] as const;

export function SurveyPage() {
  const { user, refresh } = useAuth();
  const navigate = useNavigate();
  const units = user?.unit_system ?? 'imperial';
  const [step, setStep] = useState(0);
  const [answers, setAnswers] = useState<Answers>(EMPTY);
  const [foods, setFoods] = useState<FoodLists>({
    avoided_ingredients: [],
    favorite_foods: [],
    available_foods: [],
  });
  const [allergens, setAllergens] = useState<ReferenceItem[]>([]);
  const [diets, setDiets] = useState<ReferenceItem[]>([]);
  const [customMeals, setCustomMeals] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  // Height and weight are typed in the user's units and stored metric.
  const [weightInput, setWeightInput] = useState('');
  const [feet, setFeet] = useState('5');
  const [inches, setInches] = useState('7');
  const [cm, setCm] = useState('170');

  useEffect(() => {
    async function load() {
      const [a, d] = await Promise.all([foodsApi.allergens(), foodsApi.dietaryRestrictions()]);
      setAllergens(a);
      setDiets(d);
      let current: SurveyResponse | null = null;
      try {
        current = await surveyApi.current();
      } catch (err) {
        if (!(err instanceof ApiError && err.status === 404)) throw err;
      }
      const base = current ?? {
        ...EMPTY,
        avoided_ingredients: [],
        favorite_foods: [],
        available_foods: [],
      };
      const lists = await Promise.all(
        (['avoided_ingredients', 'favorite_foods', 'available_foods'] as const).map((key) =>
          Promise.all(base[key].map((id) => foodsApi.get(id))),
        ),
      );
      setFoods({
        avoided_ingredients: lists[0] ?? [],
        favorite_foods: lists[1] ?? [],
        available_foods: lists[2] ?? [],
      });
      setAnswers({ ...EMPTY, ...base, weight_direction: base.weight_direction ?? 'maintain' });
      setCustomMeals(base.meal_structure.length > 0);
      setWeightInput(round(toDisplayWeight(base.weight_kg, units), 1).replace(/,/g, ''));
      const fi = cmToFeetInches(num(base.height_cm));
      setFeet(String(fi.feet));
      setInches(String(fi.inches));
      setCm(String(Math.round(num(base.height_cm))));
    }
    load()
      .catch((err) => setError(err instanceof Error ? err.message : 'Could not load the survey.'))
      .finally(() => setLoading(false));
  }, [units]);

  const heightCm = units === 'metric' ? num(cm) : feetInchesToCm(num(feet), num(inches));
  const weightKg = num(fromDisplayWeight(num(weightInput), units));
  const bmi = heightCm > 0 ? weightKg / (heightCm / 100) ** 2 : 0;
  const lossBlocked = answers.pregnant_or_breastfeeding
    ? 'Weight-loss goals are not available during pregnancy or breastfeeding.'
    : bmi > 0 && bmi < 18.5
      ? 'Weight-loss goals are not available when your BMI is below 18.5 (underweight).'
      : null;

  function set<K extends keyof Answers>(key: K, value: Answers[K]) {
    setAnswers((a) => ({ ...a, [key]: value }));
  }

  function toggleId(key: 'allergies' | 'dietary_restrictions', id: number) {
    setAnswers((a) => ({
      ...a,
      [key]: a[key].includes(id) ? a[key].filter((x) => x !== id) : [...a[key], id],
    }));
  }

  const body = useMemo<SurveyResponse>(
    () => ({
      ...answers,
      height_cm: heightCm.toFixed(1),
      weight_kg: weightKg.toFixed(2),
      avoided_ingredients: foods.avoided_ingredients.map((f) => f.id),
      favorite_foods: foods.favorite_foods.map((f) => f.id),
      available_foods: foods.available_foods.map((f) => f.id),
      meal_structure: customMeals ? answers.meal_structure : [],
      weekly_rate_kg: answers.weight_direction === 'maintain' ? null : answers.weekly_rate_kg,
    }),
    [answers, heightCm, weightKg, foods, customMeals],
  );

  function stepError(): string | null {
    if (step === 0) {
      if (heightCm < 100 || heightCm > 250)
        return 'Please enter a height between 100 and 250 cm (3\'4" to 8\'2").';
      if (weightKg < 30 || weightKg > 350)
        return 'Please enter a weight between 30 and 350 kg (66 to 770 lb).';
    }
    if (step === 1 && answers.weight_direction !== 'maintain' && !answers.weekly_rate_kg) {
      return 'Choose how fast you want to change your weight.';
    }
    if (step === 1 && answers.weight_direction === 'lose' && lossBlocked) return lossBlocked;
    if (step === 3 && customMeals) {
      if (answers.meal_structure.length === 0) return 'Add at least one meal.';
      const badMacro = answers.meal_structure.find((m) =>
        MACROS.some(([macro]) => {
          const low = m[`${macro}_min`];
          const high = m[`${macro}_max`];
          return low !== undefined && high !== undefined && low > high;
        }),
      );
      if (badMacro) return `Check "${badMacro.name}": a macro minimum is above its maximum.`;
      const bad = answers.meal_structure.find(
        (m) => !m.name.trim() || m.calories_min > m.calories_max,
      );
      if (bad)
        return `Check "${bad.name || 'unnamed meal'}": it needs a name, and min must be below max.`;
    }
    return null;
  }

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    const problem = stepError();
    if (problem) {
      setError(problem);
      return;
    }
    setError(null);
    if (step < STEPS.length - 1) {
      setStep(step + 1);
      return;
    }
    setSaving(true);
    try {
      await surveyApi.submit(body);
      await refresh();
      navigate('/meal-plan');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not save the survey.');
      setSaving(false);
    }
  }

  if (loading) return <Loading />;

  return (
    <section style={{ maxWidth: 760, margin: '0 auto' }}>
      <div className="page-header">
        <div>
          <h1>Dietary survey</h1>
          <p className="muted">
            Step {step + 1} of {STEPS.length}: {STEPS[step]}
          </p>
        </div>
      </div>
      <div className="steps" aria-hidden="true">
        {STEPS.map((name, i) => (
          <span key={name} className={i <= step ? 'done' : ''} />
        ))}
      </div>

      <form className="card" onSubmit={handleSubmit}>
        {step === 0 && (
          <>
            <h2>About you</h2>
            <p className="muted small">
              Used to estimate how many calories your body uses each day.
            </p>
            <div className="field-row">
              <label>
                Sex
                <select
                  value={answers.sex}
                  onChange={(e) => set('sex', e.target.value as Answers['sex'])}
                >
                  <option value="female">Female</option>
                  <option value="male">Male</option>
                  <option value="unspecified">Prefer not to say</option>
                </select>
              </label>
              <label>
                Weight ({weightLabel(units)})
                <input
                  type="number"
                  step="0.1"
                  required
                  value={weightInput}
                  onChange={(e) => setWeightInput(e.target.value)}
                />
              </label>
              {units === 'metric' ? (
                <label>
                  Height (cm)
                  <input
                    type="number"
                    required
                    value={cm}
                    onChange={(e) => setCm(e.target.value)}
                  />
                </label>
              ) : (
                <label>
                  Height (ft / in)
                  <span className="row" style={{ flexWrap: 'nowrap' }}>
                    <input
                      type="number"
                      min={3}
                      max={8}
                      value={feet}
                      onChange={(e) => setFeet(e.target.value)}
                      aria-label="Feet"
                    />
                    <input
                      type="number"
                      min={0}
                      max={11}
                      value={inches}
                      onChange={(e) => setInches(e.target.value)}
                      aria-label="Inches"
                    />
                  </span>
                </label>
              )}
            </div>
            <label>
              How active are you?
              <select
                value={answers.activity_level}
                onChange={(e) => set('activity_level', e.target.value as Answers['activity_level'])}
              >
                <option value="sedentary">Sedentary: little or no exercise</option>
                <option value="light">Lightly active: light exercise 1-3 days a week</option>
                <option value="moderate">Moderately active: exercise 3-5 days a week</option>
                <option value="active">Active: hard exercise 6-7 days a week</option>
                <option value="very_active">
                  Very active: physical job or training twice a day
                </option>
              </select>
            </label>
            <label className="inline">
              <input
                type="checkbox"
                checked={answers.pregnant_or_breastfeeding}
                onChange={(e) => set('pregnant_or_breastfeeding', e.target.checked)}
              />
              I am pregnant or breastfeeding
            </label>
            <p className="muted small" style={{ marginTop: '0.75rem' }}>
              Your units are {units === 'metric' ? 'metric' : 'imperial'}; change them in Settings.
            </p>
          </>
        )}

        {step === 1 && (
          <>
            <h2>What matters to you?</h2>
            <p className="muted small">
              0 = not at all, 5 = very much. Your plan and goals follow these.
            </p>
            {IMPORTANCES.map(({ key, label, hint }) => (
              <div className="importance" key={key}>
                <div>
                  <strong>{label}</strong>
                  <span className="hint">{hint}</span>
                </div>
                <input
                  type="range"
                  min={0}
                  max={5}
                  value={answers[key] as number}
                  onChange={(e) => set(key, Number(e.target.value) as never)}
                  aria-label={label}
                />
                <strong style={{ textAlign: 'center' }}>{answers[key] as number}</strong>
              </div>
            ))}
            <h3 style={{ marginTop: '1.25rem' }}>Weight goal</h3>
            <div className="choice-grid">
              {(['lose', 'maintain', 'gain'] as const).map((direction) => (
                <Choice
                  key={direction}
                  on={answers.weight_direction === direction}
                  disabled={direction === 'lose' && Boolean(lossBlocked)}
                  onSelect={() => {
                    set('weight_direction', direction);
                    set(
                      'weekly_rate_kg',
                      direction === 'maintain' ? null : direction === 'lose' ? '0.45' : '0.23',
                    );
                  }}
                  title={
                    { lose: 'Lose weight', maintain: 'Keep my weight', gain: 'Gain weight' }[
                      direction
                    ]
                  }
                  text={
                    {
                      lose: 'A gentle calorie deficit',
                      maintain: 'Eat at maintenance',
                      gain: 'A small surplus',
                    }[direction]
                  }
                />
              ))}
            </div>
            {lossBlocked && (
              <p className="status warn" style={{ marginTop: '0.75rem' }}>
                {lossBlocked} Please talk to a healthcare provider.
              </p>
            )}
            {answers.weight_direction !== 'maintain' && (
              <label style={{ marginTop: '1rem' }}>
                Pace
                <select
                  value={answers.weekly_rate_kg ?? ''}
                  onChange={(e) => set('weekly_rate_kg', e.target.value)}
                >
                  {PACES.map((pace) => (
                    <option key={pace.rate} value={pace.rate}>
                      {pace.label}: {pace.kcal} kcal a day{' '}
                      {answers.weight_direction === 'lose' ? 'below' : 'above'} maintenance (about{' '}
                      {rateLabel(pace.rate, units)} a week)
                    </option>
                  ))}
                </select>
                <span className="hint">
                  A starting suggestion. You can set your own calorie target any time on the Goals
                  page (never below a safe minimum, or faster than 2 lb / 0.9 kg a week).
                </span>
              </label>
            )}
          </>
        )}

        {step === 2 && (
          <>
            <h2>Food preferences</h2>
            <h3>Allergies</h3>
            <ChipToggles
              items={allergens}
              selected={answers.allergies}
              onToggle={(id) => toggleId('allergies', id)}
            />
            <h3 style={{ marginTop: '1rem' }}>Dietary restrictions</h3>
            <ChipToggles
              items={diets}
              selected={answers.dietary_restrictions}
              onToggle={(id) => toggleId('dietary_restrictions', id)}
            />
            <p className="status warn small" style={{ marginTop: '0.75rem' }}>
              {ALLERGEN_DISCLAIMER}
            </p>
            <FoodList
              title="Favorite foods"
              hint="Your plan will include these more often."
              foods={foods.favorite_foods}
              onChange={(list) => setFoods((f) => ({ ...f, favorite_foods: list }))}
            />
            <FoodList
              title="Foods you have available"
              hint="Ingredients you already have at home."
              foods={foods.available_foods}
              onChange={(list) => setFoods((f) => ({ ...f, available_foods: list }))}
            />
            <FoodList
              title="Ingredients to avoid"
              hint="Never planned, along with foods of the same kind."
              foods={foods.avoided_ingredients}
              onChange={(list) => setFoods((f) => ({ ...f, avoided_ingredients: list }))}
            />
          </>
        )}

        {step === 3 && (
          <>
            <h2>How do you want to plan?</h2>
            <div className="choice-grid">
              <Choice
                on={answers.planning_mode === 'automatic'}
                onSelect={() => set('planning_mode', 'automatic')}
                title="Automatic"
                text="We build a full week for you every Monday, from your goals and preferences."
              />
              <Choice
                on={answers.planning_mode === 'manual'}
                onSelect={() => set('planning_mode', 'manual')}
                title="Manual"
                text="Each week starts blank and you choose every meal yourself."
              />
            </div>
            <h3 style={{ marginTop: '1.25rem' }}>Meal structure</h3>
            <div className="choice-grid">
              <Choice
                on={!customMeals}
                onSelect={() => setCustomMeals(false)}
                title="Standard day"
                text="Breakfast, lunch, dinner and a snack, sized to your calorie target."
              />
              <Choice
                on={customMeals}
                onSelect={() => {
                  setCustomMeals(true);
                  if (answers.meal_structure.length === 0) set('meal_structure', DEFAULT_SLOTS);
                }}
                title="My own meals"
                text="Choose your meals and a calorie range for each."
              />
            </div>
            {customMeals && (
              <MealSlots
                slots={answers.meal_structure}
                onChange={(slots) => set('meal_structure', slots)}
              />
            )}
          </>
        )}

        <ErrorMessage error={error} />
        <div className="row between" style={{ marginTop: '1.25rem' }}>
          <button
            type="button"
            className="secondary"
            disabled={step === 0}
            onClick={() => {
              setError(null);
              setStep(step - 1);
            }}
          >
            Back
          </button>
          <button type="submit" disabled={saving}>
            {step < STEPS.length - 1 ? 'Next' : saving ? 'Building your plan…' : 'Finish'}
          </button>
        </div>
      </form>
    </section>
  );
}

function Choice({
  on,
  onSelect,
  title,
  text,
  disabled,
}: {
  on: boolean;
  onSelect: () => void;
  title: ReactNode;
  text: string;
  disabled?: boolean;
}) {
  return (
    <label
      className={`choice${on ? ' on' : ''}`}
      style={disabled ? { opacity: 0.5, cursor: 'not-allowed' } : undefined}
    >
      <input type="radio" checked={on} disabled={disabled} onChange={onSelect} />
      <strong>{title}</strong>
      <span className="muted small">{text}</span>
    </label>
  );
}

function ChipToggles({
  items,
  selected,
  onToggle,
}: {
  items: ReferenceItem[];
  selected: number[];
  onToggle: (id: number) => void;
}) {
  return (
    <div className="row">
      {items.map((item) => (
        <button
          type="button"
          key={item.id}
          className={`chip chip-toggle${selected.includes(item.id) ? ' on' : ''}`}
          aria-pressed={selected.includes(item.id)}
          onClick={() => onToggle(item.id)}
        >
          {item.name}
        </button>
      ))}
    </div>
  );
}

function FoodList({
  title,
  hint,
  foods,
  onChange,
}: {
  title: string;
  hint: string;
  foods: Food[];
  onChange: (foods: Food[]) => void;
}) {
  return (
    <div style={{ marginTop: '1.25rem' }}>
      <h3 style={{ marginBottom: '0.25rem' }}>{title}</h3>
      <p className="muted small">{hint}</p>
      <FoodPicker
        placeholder={`Add to ${title.toLowerCase()}…`}
        onPick={(food) => !foods.some((f) => f.id === food.id) && onChange([...foods, food])}
      />
      {foods.length > 0 && (
        <div className="row" style={{ marginTop: '0.5rem' }}>
          {foods.map((food) => (
            <span className="chip" key={food.id} title={food.name}>
              {shortName(food.name, 2)}
              <button
                type="button"
                className="ghost small"
                aria-label={`Remove ${food.name}`}
                onClick={() => onChange(foods.filter((f) => f.id !== food.id))}
              >
                ✕
              </button>
            </span>
          ))}
        </div>
      )}
    </div>
  );
}

function MealSlots({
  slots,
  onChange,
}: {
  slots: MealSlot[];
  onChange: (slots: MealSlot[]) => void;
}) {
  function update(i: number, changes: Partial<MealSlot>) {
    onChange(slots.map((slot, j) => (i === j ? { ...slot, ...changes } : slot)));
  }
  return (
    <div style={{ marginTop: '1rem' }}>
      {slots.map((slot, i) => (
        <div className="field-row" key={i} style={{ alignItems: 'end' }}>
          <label>
            Meal name
            <input value={slot.name} onChange={(e) => update(i, { name: e.target.value })} />
          </label>
          <label>
            Type
            <select
              value={slot.meal_type ?? 'other'}
              onChange={(e) => update(i, { meal_type: e.target.value as MealSlot['meal_type'] })}
            >
              <option value="breakfast">Breakfast</option>
              <option value="lunch">Lunch</option>
              <option value="dinner">Dinner</option>
              <option value="snack">Snack</option>
              <option value="other">Other</option>
            </select>
          </label>
          <label>
            Min kcal
            <input
              type="number"
              min={0}
              value={slot.calories_min}
              onChange={(e) => update(i, { calories_min: Number(e.target.value) })}
            />
          </label>
          <label>
            Max kcal
            <input
              type="number"
              min={0}
              value={slot.calories_max}
              onChange={(e) => update(i, { calories_max: Number(e.target.value) })}
            />
          </label>
          <label>
            <button
              type="button"
              className="secondary"
              onClick={() => onChange(slots.filter((_, j) => j !== i))}
            >
              Remove
            </button>
          </label>
          {MACROS.map(([macro, label]) => (
            <label key={macro}>
              {label} g (min / max, optional)
              <span className="row" style={{ flexWrap: 'nowrap' }}>
                <input
                  type="number"
                  min={0}
                  aria-label={`${slot.name} minimum ${label}`}
                  value={slot[`${macro}_min`] ?? ''}
                  onChange={(e) =>
                    update(i, {
                      [`${macro}_min`]: e.target.value === '' ? undefined : Number(e.target.value),
                    })
                  }
                />
                <input
                  type="number"
                  min={0}
                  aria-label={`${slot.name} maximum ${label}`}
                  value={slot[`${macro}_max`] ?? ''}
                  onChange={(e) =>
                    update(i, {
                      [`${macro}_max`]: e.target.value === '' ? undefined : Number(e.target.value),
                    })
                  }
                />
              </span>
            </label>
          ))}
          <hr
            style={{ gridColumn: '1 / -1', border: 'none', borderTop: '1px solid var(--border)' }}
          />
        </div>
      ))}
      <button
        type="button"
        className="secondary small"
        onClick={() =>
          onChange([
            ...slots,
            {
              name: `Meal ${slots.length + 1}`,
              meal_type: 'snack',
              calories_min: 100,
              calories_max: 300,
            },
          ])
        }
      >
        + Add a meal
      </button>
      <p className="hint" style={{ marginTop: '0.5rem' }}>
        Your meals are scaled to reach your daily calorie target, staying inside each range when
        possible. Macro ranges are optional: automatic plans resize foods to fit them as closely as
        the foods allow.
      </p>
    </div>
  );
}
