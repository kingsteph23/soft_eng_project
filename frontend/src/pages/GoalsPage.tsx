/** UC10 View Goals and Progress, UC12 Update Goals, UC14 Record Body Weight. */
import { useState } from 'react';
import type { FormEvent } from 'react';

import { progressApi } from '../api/endpoints';
import type {
  Goal,
  GoalProgress,
  GoalType,
  GoalsPage as GoalsData,
  NutrientProgress,
  WeightEntry,
} from '../api/types';
import { useAuth } from '../auth/AuthContext';
import { HistoryCard } from '../components/HistoryCard';
import { ErrorMessage, Loading, Modal, ProgressBar, useLoad } from '../components/ui';
import type { UnitSystem } from '../utils/format';
import {
  formatDate,
  formatWeight,
  todayIn,
  fromDisplayWeight,
  num,
  round,
  toDisplayWeight,
  weightLabel,
} from '../utils/format';

const LABELS: Record<GoalType, string> = {
  weight_change: 'Weight',
  muscle_change: 'Muscle (protein per kg)',
  daily_vitamins: 'Daily vitamins',
  new_foods: 'New foods this week',
  taste: 'Favorite foods today',
  daily_calories: 'Calories today',
  daily_protein: 'Protein today',
};

export function GoalsPage() {
  const { user } = useAuth();
  const units: UnitSystem = user?.unit_system ?? 'imperial';
  const { data, error, loading, reload } = useLoad(() => progressApi.goalsPage(), []);
  const [editing, setEditing] = useState(false);

  if (loading && !data) return <Loading />;
  if (!data) return <ErrorMessage error={error ?? 'Could not load your goals.'} />;

  return (
    <section>
      <div className="page-header">
        <div>
          <h1>Goals &amp; progress</h1>
          <p className="muted">Progress counts only the foods you checked off as eaten.</p>
        </div>
        <button type="button" onClick={() => setEditing(true)}>
          Create or update goals
        </button>
      </div>

      <div className="grid-2">
        <div className="stack">
          <div className="card">
            <h2>Today</h2>
            {data.daily_goals.length === 0 && <p className="muted">No daily goals yet.</p>}
            {data.daily_goals.map((row) => (
              <GoalRow key={row.goal.id} row={row} units={units} vitamins={data.vitamins} />
            ))}
          </div>
          <div className="card">
            <h2>Long-term</h2>
            {data.long_term_goals.map((row) => (
              <GoalRow key={row.goal.id} row={row} units={units} />
            ))}
            <div className="stat" style={{ marginTop: '0.75rem' }}>
              <span className="label">Estimated maintenance calories</span>
              <span className="value">
                {data.maintenance_calories_kcal ?? '—'} <span className="unit">kcal / day</span>
              </span>
              <span className="muted small">
                Updated every Monday from what you ate and how your weight changed.
              </span>
            </div>
          </div>
          {data.random_benefit && (
            <div
              className="card"
              style={{ background: 'var(--accent-soft)', borderColor: 'transparent' }}
            >
              <span className="chip green">Why it matters</span>
              <p style={{ margin: '0.6rem 0 0.4rem' }}>{data.random_benefit.text}</p>
              {data.random_benefit.source_url && (
                <a
                  className="small"
                  href={data.random_benefit.source_url}
                  target="_blank"
                  rel="noreferrer"
                >
                  Source
                </a>
              )}
            </div>
          )}
        </div>
        <WeightCard
          history={data.weight_history}
          units={units}
          timeZone={user?.timezone ?? 'America/New_York'}
          onRecorded={reload}
        />
      </div>

      <HistoryCard />

      {editing && (
        <EditGoals
          data={data}
          units={units}
          onClose={() => setEditing(false)}
          onSaved={async () => {
            setEditing(false);
            await reload();
          }}
        />
      )}
    </section>
  );
}

function GoalRow({
  row,
  units,
  vitamins = [],
}: {
  row: GoalProgress;
  units: UnitSystem;
  vitamins?: NutrientProgress[];
}) {
  const [open, setOpen] = useState(false);
  const { goal } = row;
  const value = num(row.value);
  const target = goal.target_value === null ? null : num(goal.target_value);
  let text: string;
  let bar: { value: number; max: number | null } | null = null;

  switch (goal.goal_type) {
    case 'daily_calories':
    case 'daily_protein': {
      const unit = goal.goal_type === 'daily_calories' ? 'kcal' : 'g';
      text = `${round(value)} / ${round(target ?? 0)} ${unit}`;
      bar = { value, max: target };
      break;
    }
    case 'weight_change': {
      const direction = { lose: 'Losing', gain: 'Gaining', maintain: 'Keeping', '': '' }[
        goal.direction ?? ''
      ];
      const rate = goal.weekly_rate_kg
        ? ` ${formatWeight(goal.weekly_rate_kg, units)}/week`
        : ' weight';
      text = `${direction}${rate}. Now ${value ? formatWeight(value, units) : '—'}`;
      if (target) text += `, target ${formatWeight(target, units)}`;
      if (row.percent_complete !== null) bar = { value: num(row.percent_complete), max: 100 };
      break;
    }
    case 'muscle_change':
      text = `${round(value, 2)} / ${round(target ?? 1.4, 1)} g protein per kg today`;
      bar = { value, max: target ?? 1.4 };
      break;
    case 'daily_vitamins':
      text =
        row.percent_complete === null
          ? 'Vitamin targets are not loaded yet'
          : `${round(value)}% of targets`;
      if (row.percent_complete !== null) bar = { value, max: 100 };
      break;
    case 'new_foods':
      text = `${round(value)} different foods eaten this week`;
      break;
    default:
      text = `${round(value)} favorite foods eaten today`;
  }

  return (
    <div style={{ padding: '0.6rem 0', borderTop: '1px solid var(--border)' }}>
      <div className="row between">
        <strong>{LABELS[goal.goal_type]}</strong>
        <span className="chip">importance {goal.importance}/5</span>
      </div>
      <div className="muted small" style={{ margin: '0.2rem 0 0.4rem' }}>
        {text}
      </div>
      {bar && <ProgressBar value={bar.value} max={bar.max} />}
      {goal.goal_type === 'daily_vitamins' && vitamins.length > 0 && (
        <>
          <button
            type="button"
            className="ghost small"
            style={{ marginTop: '0.4rem', paddingLeft: 0 }}
            aria-expanded={open}
            onClick={() => setOpen(!open)}
          >
            {open ? '▾ Hide breakdown' : `▸ Show all ${vitamins.length} vitamins and minerals`}
          </button>
          {open && <VitaminBreakdown vitamins={vitamins} />}
        </>
      )}
    </div>
  );
}

/** Each vitamin and mineral eaten today against the NIH target, lowest first. */
function VitaminBreakdown({ vitamins }: { vitamins: NutrientProgress[] }) {
  const low = vitamins.filter((v) => num(v.percent) < 50).length;
  return (
    <div style={{ marginTop: '0.5rem' }}>
      <p className="muted small" style={{ margin: '0 0 0.5rem' }}>
        From the foods you checked off today. Targets are NIH daily recommendations for your age and
        sex.{low > 0 && ` ${low} below half of the target so far.`}
      </p>
      <ul className="list vitamins">
        {vitamins.map((v) => (
          <li key={v.nutrient_usda_id}>
            <span className="vitamin-name">{v.name}</span>
            <span className="vitamin-bar">
              <ProgressBar value={num(v.percent)} max={100} />
            </span>
            <span className="macro vitamin-amount">
              {round(num(v.eaten), num(v.target) < 10 ? 1 : 0)} / {round(num(v.target), 1)} {v.unit}{' '}
              · <b>{round(num(v.percent))}%</b>
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}

function WeightCard({
  history,
  units,
  timeZone,
  onRecorded,
}: {
  history: WeightEntry[];
  units: UnitSystem;
  timeZone: string;
  onRecorded: () => Promise<void>;
}) {
  const today = todayIn(timeZone);
  const [weight, setWeight] = useState('');
  const [date, setDate] = useState(today);
  const [failure, setFailure] = useState<string | null>(null);

  async function record(event: FormEvent) {
    event.preventDefault();
    const kg = num(fromDisplayWeight(num(weight), units));
    if (kg < 30 || kg > 350) {
      setFailure('Please enter a realistic weight.');
      return;
    }
    try {
      // Today: now. An earlier day: that morning (08:00 in the browser's time).
      const when = date === today ? undefined : new Date(`${date}T08:00:00`).toISOString();
      await progressApi.recordWeight(kg.toFixed(2), when);
      setWeight('');
      setDate(today);
      setFailure(null);
      await onRecorded();
    } catch (err) {
      setFailure(err instanceof Error ? err.message : 'Could not save.');
    }
  }

  const points = [...history].reverse();
  return (
    <div className="card">
      <h2>Body weight</h2>
      <form className="row" onSubmit={record}>
        <input
          type="number"
          step="0.1"
          className="grow"
          style={{ width: 'auto', margin: 0 }}
          placeholder={`Weight (${weightLabel(units)})`}
          value={weight}
          aria-label="Weight"
          onChange={(e) => setWeight(e.target.value)}
        />
        <input
          type="date"
          style={{ width: 'auto', margin: 0 }}
          value={date}
          max={today}
          aria-label="Date of entry"
          onChange={(e) => setDate(e.target.value || today)}
        />
        <button type="submit" disabled={!weight}>
          Record
        </button>
      </form>
      <ErrorMessage error={failure} />
      {points.length > 1 && <WeightChart points={points} units={units} />}
      <ul className="list" style={{ marginTop: '0.75rem', maxHeight: 280, overflowY: 'auto' }}>
        {history.slice(0, 15).map((entry) => (
          <li key={entry.id}>
            <span className="grow">
              {entry.recorded_at &&
                formatDate(entry.recorded_at.slice(0, 10), {
                  weekday: 'short',
                  month: 'short',
                  day: 'numeric',
                })}
            </span>
            <strong>{formatWeight(entry.weight_kg, units)}</strong>
          </li>
        ))}
      </ul>
    </div>
  );
}

function WeightChart({ points, units }: { points: WeightEntry[]; units: UnitSystem }) {
  const width = 520;
  const height = 180;
  const pad = 30;
  const values = points.map((p) => toDisplayWeight(p.weight_kg, units));
  const min = Math.min(...values) - 1;
  const max = Math.max(...values) + 1;
  const x = (i: number) => pad + (i / (points.length - 1)) * (width - pad * 2);
  const y = (v: number) => height - pad - ((v - min) / (max - min)) * (height - pad * 2);
  const path = values
    .map((v, i) => `${i ? 'L' : 'M'}${x(i).toFixed(1)},${y(v).toFixed(1)}`)
    .join(' ');
  return (
    <svg
      viewBox={`0 0 ${width} ${height}`}
      role="img"
      aria-label="Weight over time"
      style={{ width: '100%', marginTop: '1rem' }}
    >
      <line x1={pad} x2={width - pad} y1={height - pad} y2={height - pad} stroke="#dfe5dc" />
      <text x={pad} y={height - 8} fontSize="11" fill="#637268">
        {formatDate((points[0]?.recorded_at ?? '').slice(0, 10), {
          month: 'short',
          day: 'numeric',
        })}
      </text>
      <text x={width - pad} y={height - 8} fontSize="11" fill="#637268" textAnchor="end">
        {formatDate((points[points.length - 1]?.recorded_at ?? '').slice(0, 10), {
          month: 'short',
          day: 'numeric',
        })}
      </text>
      <text x={pad - 4} y={y(max - 1) + 4} fontSize="11" fill="#637268" textAnchor="end">
        {round(max - 1, 1)}
      </text>
      <text x={pad - 4} y={y(min + 1) + 4} fontSize="11" fill="#637268" textAnchor="end">
        {round(min + 1, 1)}
      </text>
      <path d={path} fill="none" stroke="#2f7d5b" strokeWidth="2.5" strokeLinejoin="round" />
      {values.map((v, i) => (
        <circle key={i} cx={x(i)} cy={y(v)} r="3.5" fill="#2f7d5b" />
      ))}
    </svg>
  );
}

const OPTIONAL: { type: GoalType; horizon: Goal['horizon']; unit: string }[] = [
  { type: 'muscle_change', horizon: 'long_term', unit: 'g/kg protein' },
  { type: 'daily_vitamins', horizon: 'daily', unit: '% of targets' },
  { type: 'new_foods', horizon: 'long_term', unit: 'foods this week' },
  { type: 'taste', horizon: 'daily', unit: 'favorite foods' },
];

/** The suggested paces for a weight goal: a 250 or 500 kcal daily deficit/surplus. */
const PACES = [
  { kcal: 250, label: 'Gentle' },
  { kcal: 500, label: 'Standard' },
];
const KCAL_PER_KG = 7700;

/** Daily kcal -> weekly kg (what the backend stores), e.g. 500 -> "0.45". */
function rateFor(kcal: number): string {
  return ((kcal * 7) / KCAL_PER_KG).toFixed(2);
}

function paceOf(rate: string | null | undefined): number {
  const kcal = (num(rate) * KCAL_PER_KG) / 7;
  return kcal > 375 ? 500 : 250;
}

function EditGoals({
  data,
  units,
  onClose,
  onSaved,
}: {
  data: GoalsData;
  units: UnitSystem;
  onClose: () => void;
  onSaved: () => Promise<void>;
}) {
  const all = [...data.daily_goals, ...data.long_term_goals].map((r) => r.goal);
  const find = (type: GoalType) => all.find((g) => g.goal_type === type);
  const weight = find('weight_change');
  const calorieGoal = find('daily_calories');
  const proteinGoal = find('daily_protein');
  const [direction, setDirection] = useState<'lose' | 'maintain' | 'gain'>(
    (weight?.direction || 'maintain') as 'lose' | 'maintain' | 'gain',
  );
  const [pace, setPace] = useState(paceOf(weight?.weekly_rate_kg));
  const [target, setTarget] = useState(
    weight?.target_value
      ? round(toDisplayWeight(weight.target_value, units), 1).replace(/,/g, '')
      : '',
  );
  const [customCalories, setCustomCalories] = useState(Boolean(calorieGoal?.is_custom_target));
  const [calories, setCalories] = useState(
    String(Math.round(num(calorieGoal?.target_value ?? data.calorie_target.recommended))),
  );
  const [customProtein, setCustomProtein] = useState(Boolean(proteinGoal?.is_custom_target));
  const [protein, setProtein] = useState(
    String(Math.round(num(proteinGoal?.target_value ?? data.protein_target.recommended))),
  );
  const [importance, setImportance] = useState<Record<string, number>>(
    Object.fromEntries(
      ['weight_change', ...OPTIONAL.map((o) => o.type)].map((t) => [
        t,
        find(t as GoalType)?.importance ?? 0,
      ]),
    ),
  );
  const [failure, setFailure] = useState<string | null>(null);

  // The app's suggestion for the chosen goal: maintenance -/+ the pace, inside the safe range.
  const limits = data.calorie_target;
  const maintenance = data.maintenance_calories_kcal;
  const change = direction === 'lose' ? -pace : direction === 'gain' ? pace : 0;
  const recommended =
    maintenance === null
      ? null
      : Math.min(limits.max ?? Infinity, Math.max(limits.min ?? 0, maintenance + change));
  const lossBlocked = data.weight_loss_blocked_reason;

  async function save(event: FormEvent) {
    event.preventDefault();
    const goals: Goal[] = [
      {
        goal_type: 'weight_change',
        horizon: 'long_term',
        direction,
        weekly_rate_kg: direction === 'maintain' ? null : rateFor(pace),
        target_value: target ? fromDisplayWeight(num(target), units) : null,
        unit: 'kg',
        importance: importance.weight_change ?? 0,
      },
      ...OPTIONAL.filter((o) => (importance[o.type] ?? 0) > 0).map((o) => ({
        goal_type: o.type,
        horizon: o.horizon,
        unit: o.unit,
        target_value: null,
        importance: importance[o.type] ?? 0,
      })),
      {
        goal_type: 'daily_calories',
        horizon: 'daily',
        unit: 'kcal',
        target_value: customCalories ? String(Math.round(num(calories))) : null,
        is_custom_target: customCalories,
        importance: 3,
      },
      {
        goal_type: 'daily_protein',
        horizon: 'daily',
        unit: 'g',
        target_value: customProtein ? String(Math.round(num(protein))) : null,
        is_custom_target: customProtein,
        importance: 3,
      },
    ];
    try {
      await progressApi.updateGoals(goals);
      await onSaved();
    } catch (err) {
      setFailure(err instanceof Error ? err.message : 'Could not save your goals.');
    }
  }

  return (
    <Modal title="Create or update goals" onClose={onClose}>
      <form onSubmit={save}>
        <h3>Weight</h3>
        <div className="field-row">
          <label>
            Weight goal
            <select
              value={direction}
              onChange={(e) => setDirection(e.target.value as typeof direction)}
            >
              <option value="lose" disabled={Boolean(lossBlocked)}>
                Lose weight
              </option>
              <option value="maintain">Keep my weight</option>
              <option value="gain">Gain weight</option>
            </select>
          </label>
          {direction !== 'maintain' && (
            <label>
              Pace
              <select value={pace} onChange={(e) => setPace(Number(e.target.value))}>
                {PACES.map((p) => (
                  <option key={p.kcal} value={p.kcal}>
                    {p.label}: {p.kcal} kcal a day {direction === 'lose' ? 'below' : 'above'}{' '}
                    maintenance (about{' '}
                    {units === 'metric'
                      ? `${rateFor(p.kcal)} kg`
                      : `${round(num(rateFor(p.kcal)) / 0.45359237, 1)} lb`}{' '}
                    a week)
                  </option>
                ))}
              </select>
            </label>
          )}
          <label>
            Target weight ({weightLabel(units)}, optional)
            <input
              type="number"
              step="0.1"
              value={target}
              onChange={(e) => setTarget(e.target.value)}
            />
          </label>
        </div>
        {lossBlocked && <p className="status warn small">{lossBlocked}</p>}

        <h3>Daily targets</h3>
        <div className="card tight" style={{ marginBottom: '0.75rem' }}>
          <label className="inline">
            <input
              type="checkbox"
              checked={customCalories}
              onChange={(e) => {
                setCustomCalories(e.target.checked);
                if (e.target.checked && recommended) setCalories(String(recommended));
              }}
            />
            Set my own calorie target
          </label>
          <p className="muted small" style={{ margin: '0.4rem 0' }}>
            Recommended for this goal: <strong>{recommended ?? '—'} kcal</strong> a day
            {maintenance !== null && ` (your maintenance is about ${maintenance} kcal)`}.
          </p>
          {customCalories && (
            <label style={{ margin: 0 }}>
              My target (kcal a day)
              <input
                type="number"
                min={limits.min ?? undefined}
                max={limits.max ?? undefined}
                value={calories}
                onChange={(e) => setCalories(e.target.value)}
              />
              <span className="hint">
                Allowed for you: {limits.min} to {limits.max} kcal. The lower limit keeps you above
                a safe minimum and no faster than 0.9 kg (2 lb) of loss a week.
              </span>
            </label>
          )}
        </div>
        <div className="card tight">
          <label className="inline">
            <input
              type="checkbox"
              checked={customProtein}
              onChange={(e) => {
                setCustomProtein(e.target.checked);
                if (e.target.checked && data.protein_target.recommended) {
                  setProtein(String(data.protein_target.recommended));
                }
              }}
            />
            Set my own protein target
          </label>
          <p className="muted small" style={{ margin: '0.4rem 0' }}>
            Recommended now: <strong>{data.protein_target.recommended ?? '—'} g</strong> a day (1.4
            g per kg when muscle matters to you, otherwise 0.8 g per kg).
          </p>
          {customProtein && (
            <label style={{ margin: 0 }}>
              My target (g a day)
              <input
                type="number"
                min={data.protein_target.min ?? undefined}
                max={data.protein_target.max ?? undefined}
                value={protein}
                onChange={(e) => setProtein(e.target.value)}
              />
              <span className="hint">
                Allowed: {data.protein_target.min} to {data.protein_target.max} g (0.8 to 3.1 g per
                kg of body weight).
              </span>
            </label>
          )}
        </div>

        <h3 style={{ marginTop: '1rem' }}>How much each goal matters (0 removes it)</h3>
        {[{ type: 'weight_change' as GoalType }, ...OPTIONAL].map(({ type }) => (
          <div className="importance" key={type}>
            <strong>{LABELS[type]}</strong>
            <input
              type="range"
              min={0}
              max={5}
              value={importance[type] ?? 0}
              aria-label={LABELS[type]}
              onChange={(e) => setImportance({ ...importance, [type]: Number(e.target.value) })}
            />
            <strong style={{ textAlign: 'center' }}>{importance[type] ?? 0}</strong>
          </div>
        ))}
        <p className="muted small">
          Automatic plans use these goals from next time they are generated. Calorie and protein
          targets you leave on &quot;recommended&quot; update as your estimate and weight change.
        </p>
        <ErrorMessage error={failure} />
        <div className="row between">
          <button type="button" className="secondary" onClick={onClose}>
            Cancel
          </button>
          <button type="submit">Save goals</button>
        </div>
      </form>
    </Modal>
  );
}
