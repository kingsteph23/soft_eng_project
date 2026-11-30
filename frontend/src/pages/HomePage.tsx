/** The "Home" hub of the state diagram: today at a glance, and every feature one click away. */
import { Link } from 'react-router';

import { mealPlansApi, progressApi } from '../api/endpoints';
import type { MealItem } from '../api/types';
import { useAuth } from '../auth/AuthContext';
import { ErrorMessage, Loading, Macros, ProgressBar, useLoad } from '../components/ui';
import {
  formatDate,
  formatWeight,
  itemMacros,
  num,
  round,
  shortName,
  todayIn,
  totalsToNumbers,
  weekdayIndex,
} from '../utils/format';
import { formatAmount } from '../utils/portions';

const ZERO = { calories_kcal: 0, protein_g: 0, carbs_g: 0, fat_g: 0 };

export function HomePage() {
  const { user } = useAuth();
  const tz = user?.timezone ?? 'America/New_York';
  const today = todayIn(tz);
  const surveyDone = Boolean(user?.has_completed_survey);

  const { data, error, loading, setData } = useLoad(async () => {
    if (!surveyDone) return null;
    const [plan, goals] = await Promise.all([mealPlansApi.week(), progressApi.goalsPage()]);
    return { plan, goals };
  }, [surveyDone]);

  async function toggle(item: MealItem) {
    if (!data || item.id === undefined) return;
    await mealPlansApi.setChecked(item.id, !item.checked);
    const [plan, goals] = await Promise.all([mealPlansApi.week(), progressApi.goalsPage()]);
    setData({ plan, goals });
  }

  const greeting = `Welcome${user?.display_name ? `, ${user.display_name}` : ''}`;

  if (!surveyDone) {
    return (
      <section className="stack">
        <h1>{greeting}</h1>
        <div className="card">
          <h2>Let&apos;s set up your plan</h2>
          <p className="muted">
            Answer a short dietary survey: your goals, foods you like or avoid, and how you want to
            plan. We&apos;ll estimate your calories and can build your first week for you.
          </p>
          <Link className="btn" to="/survey">
            Take the survey
          </Link>
        </div>
      </section>
    );
  }

  if (loading && !data) return <Loading />;
  if (error || !data) return <ErrorMessage error={error ?? 'Could not load your day.'} />;

  const { plan, goals } = data;
  const day = weekdayIndex(today);
  const dayTotals = plan.daily_totals[day] ?? plan.daily_totals[0];
  const todayTotals = dayTotals ? totalsToNumbers(dayTotals.eaten) : ZERO;
  const planned = dayTotals ? totalsToNumbers(dayTotals.planned) : ZERO;
  const calorieGoal = goals.daily_goals.find((g) => g.goal.goal_type === 'daily_calories');
  const proteinGoal = goals.daily_goals.find((g) => g.goal.goal_type === 'daily_protein');
  const meals = plan.meals.filter((m) => m.day_of_week === day);
  const latestWeight = goals.weight_history[0];
  const units = user?.unit_system ?? 'imperial';

  return (
    <section>
      <div className="page-header">
        <div>
          <h1>{greeting}</h1>
          <p className="muted">
            {formatDate(today, { weekday: 'long', month: 'long', day: 'numeric' })}
          </p>
        </div>
        <Link className="btn" to="/meal-plan">
          Open meal plan
        </Link>
      </div>

      <div className="grid-3" style={{ marginBottom: '1rem' }}>
        <div className="card stat">
          <span className="label">Calories eaten today</span>
          <span className="value">
            {round(todayTotals.calories_kcal)}{' '}
            <span className="unit">/ {round(num(calorieGoal?.goal.target_value))} kcal</span>
          </span>
          <ProgressBar
            value={todayTotals.calories_kcal}
            max={num(calorieGoal?.goal.target_value)}
          />
        </div>
        <div className="card stat">
          <span className="label">Protein today</span>
          <span className="value">
            {round(todayTotals.protein_g)}{' '}
            <span className="unit">/ {round(num(proteinGoal?.goal.target_value))} g</span>
          </span>
          <ProgressBar value={todayTotals.protein_g} max={num(proteinGoal?.goal.target_value)} />
        </div>
        <div className="card stat">
          <span className="label">Latest weight</span>
          <span className="value">
            {latestWeight ? formatWeight(latestWeight.weight_kg, units) : '—'}
          </span>
          <Link to="/goals" className="small">
            Record your weight
          </Link>
        </div>
      </div>

      <div className="grid-2">
        <div className="card">
          <div className="row between">
            <h2 style={{ margin: 0 }}>Today&apos;s meals</h2>
            <span className="macro">Planned: {round(planned.calories_kcal)} kcal</span>
          </div>
          <p className="muted small" style={{ marginTop: '0.25rem' }}>
            Check off what you ate. Only checked foods count toward your progress.
          </p>
          {meals.length === 0 ? (
            <p className="empty">
              Nothing planned today. <Link to="/meal-plan">Add foods to your plan</Link>
            </p>
          ) : (
            <ul className="list">
              {meals.flatMap((meal) =>
                meal.items.map((item) => (
                  <li key={item.id}>
                    <input
                      type="checkbox"
                      className="check"
                      checked={Boolean(item.checked)}
                      onChange={() => void toggle(item)}
                      aria-label={`Ate ${item.food?.name}`}
                    />
                    <div className="grow">
                      <div style={item.checked ? { textDecoration: 'line-through' } : undefined}>
                        {shortName(item.food?.name ?? '')}
                      </div>
                      <span className="muted small">
                        {meal.name} ·{' '}
                        {formatAmount(num(item.quantity_g), item.food_portions, item.portion_id)} ·{' '}
                        {round(itemMacros(item.food, item.quantity_g).calories_kcal)} kcal
                      </span>
                    </div>
                  </li>
                )),
              )}
            </ul>
          )}
        </div>

        <div className="stack">
          {goals.random_benefit && (
            <div
              className="card"
              style={{ background: 'var(--accent-soft)', borderColor: 'transparent' }}
            >
              <span className="chip green">Did you know?</span>
              <p style={{ margin: '0.6rem 0 0.4rem' }}>{goals.random_benefit.text}</p>
              {goals.random_benefit.source_url && (
                <a
                  className="small"
                  href={goals.random_benefit.source_url}
                  target="_blank"
                  rel="noreferrer"
                >
                  Source
                </a>
              )}
            </div>
          )}
          <div className="card">
            <h2>Eaten so far</h2>
            <Macros macros={todayTotals} />
          </div>
          <div className="tiles">
            <Link to="/meal-plan">
              Meal Plan<span>View and edit your week</span>
            </Link>
            <Link to="/foods">
              Foods &amp; Recipes<span>Search, create, save</span>
            </Link>
            <Link to="/goals">
              Goals<span>Progress and weight</span>
            </Link>
            <Link to="/calendar">
              Calendar<span>Your streak</span>
            </Link>
            <Link to="/survey">
              Retake survey<span>Update preferences</span>
            </Link>
          </div>
        </div>
      </div>
    </section>
  );
}
