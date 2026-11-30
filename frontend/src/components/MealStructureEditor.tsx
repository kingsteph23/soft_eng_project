/**
 * UC4 meal structure editor (survey and Settings): each meal's name, type, calorie range,
 * optional macro ranges, and WHAT IT IS MADE OF: food groups with a min-max count, e.g.
 * Lunch = Main dish 1-2 + Side 1-2. Automatic plans follow it.
 */
import type { MealGroup, MealSlot, MealStructureInfo, MealType } from '../api/types';

const MEAL_TYPES: MealType[] = ['breakfast', 'lunch', 'dinner', 'snack', 'other'];
const MACROS = [
  ['protein_g', 'Protein'],
  ['carbs_g', 'Carbs'],
  ['fat_g', 'Fat'],
] as const;

// Typical calories of one normal portion per group (medians of USDA's FNDDS foods), used only
// to warn when a meal's groups clearly cannot fit its calorie range.
const TYPICAL_KCAL: Record<string, number> = {
  main: 282,
  protein: 173,
  grain: 142,
  vegetable: 44,
  fruit: 69,
  dairy: 100,
  side: 89,
  drink: 114,
  snack: 147,
  treat: 234,
};

type Choices = Pick<MealStructureInfo, 'group_choices' | 'default_groups' | 'max_per_group'>;

/** A problem that must be fixed before saving, or null. */
// eslint-disable-next-line react-refresh/only-export-components
export function structureProblem(slots: MealSlot[]): string | null {
  if (slots.length === 0) return 'Add at least one meal.';
  for (const slot of slots) {
    const name = slot.name.trim() || 'a meal';
    if (!slot.name.trim()) return 'Every meal needs a name.';
    if (slot.calories_min > slot.calories_max) {
      return `${name}: the minimum calories are above the maximum.`;
    }
    for (const [macro, label] of MACROS) {
      const low = slot[`${macro}_min`];
      const high = slot[`${macro}_max`];
      if (low !== undefined && high !== undefined && low > high) {
        return `${name}: the ${label.toLowerCase()} minimum is above its maximum.`;
      }
    }
    const groups = slot.groups ?? [];
    if (groups.some((g) => g.min > g.max))
      return `${name}: a group's minimum is above its maximum.`;
    if (groups.length > 0 && groups.every((g) => g.max === 0)) {
      return `${name}: choose at least one food.`;
    }
    if (new Set(groups.map((g) => g.group)).size !== groups.length) {
      return `${name}: each food group can appear only once.`;
    }
  }
  return null;
}

/** A warning (not an error) when a meal's groups clearly cannot fit its calories. */
function fitWarning(slot: MealSlot, groups: MealGroup[]): string | null {
  const least = groups.reduce((sum, g) => sum + g.min * (TYPICAL_KCAL[g.group] ?? 120), 0);
  const most = groups.reduce((sum, g) => sum + g.max * (TYPICAL_KCAL[g.group] ?? 120), 0);
  if (least * 0.5 > slot.calories_max) {
    return `That is a lot of food for ${slot.calories_max} kcal: portions will be small.`;
  }
  if (most * 2 < slot.calories_min) {
    return `These groups may not reach ${slot.calories_min} kcal: portions will be large.`;
  }
  return null;
}

export function MealStructureEditor({
  slots,
  onChange,
  choices,
}: {
  slots: MealSlot[];
  onChange: (slots: MealSlot[]) => void;
  choices: Choices;
}) {
  const labels = Object.fromEntries(choices.group_choices.map((c) => [c.value, c.label]));
  const defaultsFor = (type?: MealType) =>
    choices.default_groups[type ?? 'other'] ?? choices.default_groups.other ?? [];

  function update(i: number, changes: Partial<MealSlot>) {
    onChange(slots.map((slot, j) => (i === j ? { ...slot, ...changes } : slot)));
  }

  function setGroups(i: number, groups: MealGroup[]) {
    update(i, { groups });
  }

  return (
    <div className="stack" style={{ marginTop: '1rem' }}>
      {slots.map((slot, i) => {
        const groups = slot.groups?.length ? slot.groups : defaultsFor(slot.meal_type);
        const warning = fitWarning(slot, groups);
        const unused = choices.group_choices.filter(
          (c) => !groups.some((g) => g.group === c.value),
        );
        return (
          <div className="card tight" key={i}>
            <div className="field-row" style={{ alignItems: 'end' }}>
              <label>
                Meal name
                <input value={slot.name} onChange={(e) => update(i, { name: e.target.value })} />
              </label>
              <label>
                Type
                <select
                  value={slot.meal_type ?? 'other'}
                  onChange={(e) => update(i, { meal_type: e.target.value as MealType })}
                >
                  {MEAL_TYPES.map((t) => (
                    <option key={t} value={t}>
                      {t.charAt(0).toUpperCase() + t.slice(1)}
                    </option>
                  ))}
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
                  Remove meal
                </button>
              </label>
            </div>

            <strong className="small">What this meal is made of</strong>
            <ul className="list group-rows">
              {groups.map((g, gi) => (
                <li key={g.group}>
                  <select
                    value={g.group}
                    aria-label={`${slot.name} food group`}
                    onChange={(e) =>
                      setGroups(
                        i,
                        groups.map((x, j) => (j === gi ? { ...x, group: e.target.value } : x)),
                      )
                    }
                  >
                    {[{ value: g.group, label: labels[g.group] ?? g.group }, ...unused].map((c) => (
                      <option key={c.value} value={c.value}>
                        {c.label}
                      </option>
                    ))}
                  </select>
                  <span className="muted small">from</span>
                  <input
                    type="number"
                    min={0}
                    max={choices.max_per_group}
                    value={g.min}
                    aria-label={`${labels[g.group]} minimum`}
                    onChange={(e) =>
                      setGroups(
                        i,
                        groups.map((x, j) =>
                          j === gi ? { ...x, min: Number(e.target.value) } : x,
                        ),
                      )
                    }
                  />
                  <span className="muted small">to</span>
                  <input
                    type="number"
                    min={0}
                    max={choices.max_per_group}
                    value={g.max}
                    aria-label={`${labels[g.group]} maximum`}
                    onChange={(e) =>
                      setGroups(
                        i,
                        groups.map((x, j) =>
                          j === gi ? { ...x, max: Number(e.target.value) } : x,
                        ),
                      )
                    }
                  />
                  <button
                    type="button"
                    className="ghost small"
                    aria-label={`Remove ${labels[g.group]}`}
                    onClick={() =>
                      setGroups(
                        i,
                        groups.filter((_, j) => j !== gi),
                      )
                    }
                  >
                    ✕
                  </button>
                </li>
              ))}
            </ul>
            <div className="row">
              {unused.length > 0 && (
                <button
                  type="button"
                  className="secondary small"
                  onClick={() =>
                    setGroups(i, [...groups, { group: unused[0]!.value, min: 0, max: 1 }])
                  }
                >
                  + Add a food group
                </button>
              )}
              <button
                type="button"
                className="ghost small"
                onClick={() => setGroups(i, defaultsFor(slot.meal_type))}
              >
                Reset to the usual {slot.meal_type ?? 'meal'}
              </button>
            </div>
            {warning && (
              <p className="status warn small" style={{ marginTop: '0.5rem' }}>
                {warning}
              </p>
            )}

            <details style={{ marginTop: '0.75rem' }}>
              <summary className="small">Macro ranges for this meal (optional)</summary>
              <div className="field-row" style={{ marginTop: '0.5rem' }}>
                {MACROS.map(([macro, label]) => (
                  <label key={macro}>
                    {label} g (min / max)
                    <span className="row" style={{ flexWrap: 'nowrap' }}>
                      <input
                        type="number"
                        min={0}
                        aria-label={`${slot.name} minimum ${label}`}
                        value={slot[`${macro}_min`] ?? ''}
                        onChange={(e) =>
                          update(i, {
                            [`${macro}_min`]:
                              e.target.value === '' ? undefined : Number(e.target.value),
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
                            [`${macro}_max`]:
                              e.target.value === '' ? undefined : Number(e.target.value),
                          })
                        }
                      />
                    </span>
                  </label>
                ))}
              </div>
            </details>
          </div>
        );
      })}
      <div>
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
                groups: defaultsFor('snack'),
              },
            ])
          }
        >
          + Add a meal
        </button>
      </div>
      <p className="hint">
        Meals are scaled to reach your daily calorie target, staying inside each range when
        possible. A &quot;Side&quot; is a vegetable, fruit, grain or dairy food that goes with the
        meal. Treats only appear in meals where you add a Treat group.
      </p>
    </div>
  );
}
