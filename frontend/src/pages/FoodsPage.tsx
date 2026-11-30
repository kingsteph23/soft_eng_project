/** Food Database, Recipe Database and UC8 Save Custom Preset (custom foods and recipes). */
import { useEffect, useState } from 'react';
import type { FormEvent } from 'react';

import { foodsApi, recipesApi } from '../api/endpoints';
import type { CustomFoodInput, Food, Recipe, RecipeIngredient } from '../api/types';
import { AmountInput } from '../components/AmountInput';
import { FoodDetails } from '../components/FoodDetails';
import { FoodPicker } from '../components/FoodPicker';
import { Stars, useRatings } from '../components/Ratings';
import { isMeasure } from '../utils/portions';
import { ErrorMessage, Loading, Macros, Modal, useLoad } from '../components/ui';
import { itemMacros, num, round, shortName } from '../utils/format';

type Tab = 'database' | 'mine' | 'recipes';

export function FoodsPage() {
  const [tab, setTab] = useState<Tab>('database');
  return (
    <section>
      <div className="page-header">
        <div>
          <h1>Foods &amp; recipes</h1>
          <p className="muted">
            About 13,000 foods from USDA FoodData Central, plus your own foods and recipes.
          </p>
        </div>
      </div>
      <div className="tabs" role="tablist">
        {(
          [
            ['database', 'Food database'],
            ['mine', 'My foods'],
            ['recipes', 'Recipes'],
          ] as const
        ).map(([key, label]) => (
          <button
            key={key}
            type="button"
            role="tab"
            aria-selected={tab === key}
            className={tab === key ? 'active' : ''}
            onClick={() => setTab(key)}
          >
            {label}
          </button>
        ))}
      </div>
      {tab === 'database' && <FoodDatabase />}
      {tab === 'mine' && <MyFoods />}
      {tab === 'recipes' && <Recipes />}
    </section>
  );
}

function FoodDatabase() {
  const [query, setQuery] = useState('');
  const [found, setFound] = useState<{ results: Food[]; count: number }>({ results: [], count: 0 });
  const active = query.trim().length >= 2;
  const results = active ? found.results : [];
  const count = active ? found.count : 0;
  const [selected, setSelected] = useState<number | null>(null);

  useEffect(() => {
    if (query.trim().length < 2) return;
    let current = true;
    const timer = window.setTimeout(() => {
      void foodsApi.search(query.trim()).then((page) => {
        if (current) setFound({ results: page.results, count: page.count });
      });
    }, 250);
    return () => {
      current = false;
      window.clearTimeout(timer);
    };
  }, [query]);

  return (
    <div className="card">
      <input
        type="search"
        autoFocus
        placeholder='Search, e.g. "chicken breast roasted" or "greek yogurt"'
        aria-label="Search foods"
        value={query}
        onChange={(e) => setQuery(e.target.value)}
      />
      {count > 0 && (
        <p className="muted small" style={{ marginTop: '0.75rem' }}>
          {count} foods found{count > results.length ? `, showing the best ${results.length}` : ''}.
          Values per 100 g. USDA lists some foods more than once; their versions are shown together,
          each with its own numbers.
        </p>
      )}
      <ul className="list">
        {results.flatMap((food) => [
          <li key={food.id} className="clickable" onClick={() => setSelected(food.id)}>
            <div className="grow">
              <div title={food.name}>
                {shortName(food.name, 5)}{' '}
                {food.source === 'custom' && <span className="chip green">mine</span>}
                {(food.other_versions?.length ?? 0) > 0 && (
                  <span className="chip">{food.other_versions!.length + 1} versions</span>
                )}
              </div>
              <span className="muted small">{food.category || food.brand}</span>
            </div>
            <Macros macros={itemMacros(food, 100)} />
          </li>,
          ...(food.other_versions ?? []).map((version) => (
            <li
              key={version.id}
              className="clickable version-row"
              onClick={() => setSelected(version.id)}
            >
              <div className="grow">
                <div className="small" title={version.name}>
                  another version: {shortName(version.name, 5)}
                </div>
                <span className="muted small">{version.category}</span>
              </div>
              <Macros macros={itemMacros(version, 100)} />
            </li>
          )),
        ])}
      </ul>
      {query.trim().length >= 2 && count === 0 && <p className="empty">No foods found.</p>}
      {selected !== null && <FoodDetails id={selected} onClose={() => setSelected(null)} />}
    </div>
  );
}

const NUTRITION_FIELDS: [keyof CustomFoodInput, string][] = [
  ['calories_kcal', 'Calories (kcal)'],
  ['protein_g', 'Protein (g)'],
  ['carbs_g', 'Carbs (g)'],
  ['fat_g', 'Fat (g)'],
  ['fiber_g', 'Fiber (g)'],
  ['sugar_g', 'Sugar (g)'],
  ['sodium_mg', 'Sodium (mg)'],
];

function MyFoods() {
  const { data, error, loading, reload } = useLoad(() => foodsApi.search('', 'custom'), []);
  const [form, setForm] = useState<Record<string, string>>({});
  const [portion, setPortion] = useState({ description: '', grams: '' });
  const [message, setMessage] = useState<string | null>(null);
  const [failure, setFailure] = useState<string | null>(null);

  async function create(event: FormEvent) {
    event.preventDefault();
    const food: CustomFoodInput = {
      name: form.name ?? '',
      brand: form.brand ?? '',
      calories_kcal: form.calories_kcal ?? '0',
      portions:
        portion.description && Number(portion.grams) > 0
          ? [{ description: portion.description, gram_weight: portion.grams, position: 0 }]
          : [],
    };
    for (const [field] of NUTRITION_FIELDS) {
      if (form[field] !== undefined && form[field] !== '') {
        (food as Record<string, unknown>)[field] = form[field];
      }
    }
    try {
      await foodsApi.createCustom(food);
      setForm({});
      setPortion({ description: '', grams: '' });
      setFailure(null);
      setMessage(`Saved "${food.name}". You can now add it to meals and recipes.`);
      await reload();
    } catch (err) {
      setFailure(err instanceof Error ? err.message : 'Could not save the food.');
    }
  }

  async function archive(food: Food) {
    if (!window.confirm(`Remove "${food.name}" from your foods? Past meal plans keep it.`)) return;
    await foodsApi.archiveCustom(food.id);
    await reload();
  }

  return (
    <div className="grid-2">
      <form className="card" onSubmit={create}>
        <h2>New custom food</h2>
        <p className="muted small">
          For foods not in the database, e.g. a takeout meal or a product. Values per 100 g.
        </p>
        <div className="field-row">
          <label>
            Name
            <input
              required
              value={form.name ?? ''}
              onChange={(e) => setForm({ ...form, name: e.target.value })}
            />
          </label>
          <label>
            Brand (optional)
            <input
              value={form.brand ?? ''}
              onChange={(e) => setForm({ ...form, brand: e.target.value })}
            />
          </label>
        </div>
        <div className="field-row">
          {NUTRITION_FIELDS.map(([field, label]) => (
            <label key={field}>
              {label}
              <input
                type="number"
                min={0}
                step="0.1"
                required={field === 'calories_kcal'}
                value={form[field] ?? ''}
                onChange={(e) => setForm({ ...form, [field]: e.target.value })}
              />
            </label>
          ))}
        </div>
        <div className="field-row">
          <label>
            Portion (optional)
            <input
              placeholder="e.g. 1 bottle"
              value={portion.description}
              onChange={(e) => setPortion({ ...portion, description: e.target.value })}
            />
          </label>
          <label>
            Portion weight (g)
            <input
              type="number"
              min={1}
              value={portion.grams}
              onChange={(e) => setPortion({ ...portion, grams: e.target.value })}
            />
          </label>
        </div>
        <ErrorMessage error={failure} />
        {message && <p className="status">{message}</p>}
        <button type="submit">Save food</button>
      </form>
      <div className="card">
        <h2>My foods</h2>
        {loading && <Loading />}
        <ErrorMessage error={error} />
        {data?.results.length === 0 && <p className="muted">No custom foods yet.</p>}
        <ul className="list">
          {data?.results.map((food) => (
            <li key={food.id}>
              <div className="grow">
                <strong>{food.name}</strong>{' '}
                {food.brand && <span className="muted small">{food.brand}</span>}
                <div>
                  <Macros macros={itemMacros(food, 100)} />{' '}
                  <span className="muted small">per 100 g</span>
                </div>
              </div>
              <button type="button" className="ghost small" onClick={() => void archive(food)}>
                Remove
              </button>
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}

function Recipes() {
  const { data: recipes, error, loading, reload } = useLoad(() => recipesApi.list(), []);
  const ratings = useRatings();
  const [editing, setEditing] = useState<Recipe | null>(null);
  const [viewing, setViewing] = useState<Recipe | null>(null);

  async function archive(recipe: Recipe) {
    if (recipe.id === undefined || !window.confirm(`Remove "${recipe.name}"?`)) return;
    await recipesApi.archive(recipe.id);
    await reload();
  }

  return (
    <div className="stack">
      <div className="row between">
        <p className="muted" style={{ margin: 0 }}>
          Shared recipes are written by the app&apos;s administrators; yours are private. Insert any
          recipe into a meal from the meal plan.
        </p>
        <button
          type="button"
          onClick={() =>
            setEditing({
              name: '',
              instructions: '',
              servings: 1,
              prep_time_minutes: null,
              ingredients: [],
            })
          }
        >
          + New recipe
        </button>
      </div>
      {loading && <Loading />}
      <ErrorMessage error={error} />
      <div className="grid-3">
        {recipes?.map((recipe) => (
          <div className="card" key={recipe.id}>
            <div className="row between">
              <h3 style={{ margin: 0 }}>{recipe.name}</h3>
              {recipe.is_shared ? (
                <span className="chip">shared</span>
              ) : (
                <span className="chip green">mine</span>
              )}
            </div>
            {recipe.id !== undefined && (
              <Stars
                value={ratings.starsFor({ recipe_id: recipe.id })}
                label={recipe.name}
                onRate={(stars) => void ratings.rate({ recipe_id: recipe.id }, stars)}
              />
            )}
            <p className="muted small" style={{ margin: '0.35rem 0' }}>
              {recipe.servings} serving{recipe.servings === 1 ? '' : 's'}
              {recipe.prep_time_minutes ? ` · ${recipe.prep_time_minutes} min` : ''} ·{' '}
              {recipe.ingredients.length} ingredients
            </p>
            {recipe.nutrition && (
              <p style={{ margin: '0 0 0.75rem' }}>
                <Macros macros={recipe.nutrition.per_serving} />{' '}
                <span className="muted small">per serving</span>
              </p>
            )}
            <div className="row">
              <button type="button" className="secondary small" onClick={() => setViewing(recipe)}>
                View
              </button>
              {!recipe.is_shared && (
                <>
                  <button
                    type="button"
                    className="secondary small"
                    onClick={() => setEditing(recipe)}
                  >
                    Edit
                  </button>
                  <button
                    type="button"
                    className="ghost small"
                    onClick={() => void archive(recipe)}
                  >
                    Remove
                  </button>
                </>
              )}
            </div>
          </div>
        ))}
      </div>
      {recipes?.length === 0 && <p className="empty">No recipes yet.</p>}
      {viewing && (
        <Modal title={viewing.name} onClose={() => setViewing(null)}>
          <ul className="list">
            {viewing.ingredients.map((line) => (
              <li key={line.id}>
                <span className="grow" title={line.food?.name}>
                  {shortName(line.food?.name ?? '', 4)}
                </span>
                <span className="macro">{round(num(line.quantity_g))} g</span>
              </li>
            ))}
          </ul>
          {viewing.instructions && (
            <p style={{ marginTop: '1rem', whiteSpace: 'pre-wrap' }}>{viewing.instructions}</p>
          )}
          {viewing.nutrition && (
            <p className="muted small">
              Whole recipe: <Macros macros={viewing.nutrition.total} />
            </p>
          )}
        </Modal>
      )}
      {editing && (
        <RecipeEditor
          recipe={editing}
          onClose={() => setEditing(null)}
          onSaved={async () => {
            setEditing(null);
            await reload();
          }}
        />
      )}
    </div>
  );
}

function RecipeEditor({
  recipe,
  onClose,
  onSaved,
}: {
  recipe: Recipe;
  onClose: () => void;
  onSaved: () => Promise<void>;
}) {
  const [draft, setDraft] = useState<Recipe>(recipe);
  const [failure, setFailure] = useState<string | null>(null);

  function setLine(i: number, change: Partial<RecipeIngredient>) {
    setDraft((d) => ({
      ...d,
      ingredients: d.ingredients.map((l, j) => (i === j ? { ...l, ...change } : l)),
    }));
  }

  const total = draft.ingredients.reduce(
    (sum, line) => sum + itemMacros(line.food, line.quantity_g).calories_kcal,
    0,
  );

  async function save(event: FormEvent) {
    event.preventDefault();
    const body: Recipe = {
      ...draft,
      ingredients: draft.ingredients.map((line, i) => ({
        food_id: line.food_id ?? line.food?.id,
        quantity_g: line.quantity_g,
        portion_id: line.portion_id ?? null,
        position: i,
      })),
    };
    try {
      if (draft.id !== undefined) await recipesApi.update(draft.id, body);
      else await recipesApi.create(body);
      await onSaved();
    } catch (err) {
      setFailure(err instanceof Error ? err.message : 'Could not save the recipe.');
    }
  }

  return (
    <Modal title={recipe.id ? 'Edit recipe' : 'New recipe'} onClose={onClose}>
      <form onSubmit={save}>
        <label>
          Name
          <input
            required
            value={draft.name}
            onChange={(e) => setDraft({ ...draft, name: e.target.value })}
          />
        </label>
        <div className="field-row">
          <label>
            Servings
            <input
              type="number"
              min={1}
              required
              value={draft.servings}
              onChange={(e) => setDraft({ ...draft, servings: Number(e.target.value) })}
            />
          </label>
          <label>
            Prep time (min)
            <input
              type="number"
              min={0}
              value={draft.prep_time_minutes ?? ''}
              onChange={(e) =>
                setDraft({
                  ...draft,
                  prep_time_minutes: e.target.value ? Number(e.target.value) : null,
                })
              }
            />
          </label>
        </div>
        <h3>Ingredients (amounts for the whole recipe)</h3>
        <ul className="list">
          {draft.ingredients.map((line, i) => (
            <li key={i}>
              <span className="grow" title={line.food?.name}>
                {shortName(line.food?.name ?? '', 3)}
              </span>
              <AmountInput
                grams={line.quantity_g}
                portionId={line.portion_id}
                portions={line.food_portions}
                onChange={(grams, portionId) =>
                  setLine(i, { quantity_g: grams, portion_id: portionId })
                }
              />
              <button
                type="button"
                className="ghost"
                aria-label="Remove ingredient"
                onClick={() =>
                  setDraft({ ...draft, ingredients: draft.ingredients.filter((_, j) => j !== i) })
                }
              >
                ✕
              </button>
            </li>
          ))}
        </ul>
        <div style={{ margin: '0.75rem 0 1rem' }}>
          <FoodPicker
            placeholder="Add an ingredient…"
            onPick={async (food) => {
              // Start with one household measure (e.g. "1 cup") when the food has one.
              const detail = await foodsApi.get(food.id).catch(() => null);
              const measure = detail?.portions.find(isMeasure);
              setDraft((d) => ({
                ...d,
                ingredients: [
                  ...d.ingredients,
                  {
                    food,
                    food_id: food.id,
                    food_portions: detail?.portions ?? [],
                    quantity_g: measure ? String(measure.gram_weight) : '100',
                    portion_id: measure?.id ?? null,
                    position: d.ingredients.length,
                  },
                ],
              }));
            }}
          />
        </div>
        <p className="muted small">
          {round(total)} kcal in total · {round(total / Math.max(draft.servings, 1))} kcal per
          serving
        </p>
        <label>
          Instructions
          <textarea
            rows={4}
            value={draft.instructions}
            onChange={(e) => setDraft({ ...draft, instructions: e.target.value })}
          />
        </label>
        <ErrorMessage error={failure} />
        <div className="row between">
          <button type="button" className="secondary" onClick={onClose}>
            Cancel
          </button>
          <button type="submit" disabled={draft.ingredients.length === 0}>
            Save recipe
          </button>
        </div>
      </form>
    </Modal>
  );
}
