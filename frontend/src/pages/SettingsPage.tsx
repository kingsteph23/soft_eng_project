/** Settings: display name, timezone, units, delete account. Working (PATCH /api/auth/me/). */
import { useState } from 'react';
import type { FormEvent } from 'react';
import { useNavigate } from 'react-router';

import { authApi, surveyApi } from '../api/endpoints';
import type { MealSlot, User } from '../api/types';
import { useAuth } from '../auth/AuthContext';
import { MealStructureEditor, structureProblem } from '../components/MealStructureEditor';
import { ErrorMessage, Loading, useLoad } from '../components/ui';
import { browserTimezone } from '../utils/timezone';

export function SettingsPage() {
  const { user, refresh } = useAuth();
  const navigate = useNavigate();
  const [displayName, setDisplayName] = useState(user?.display_name ?? '');
  const [timezone, setTimezone] = useState(user?.timezone ?? browserTimezone());
  const [unitSystem, setUnitSystem] = useState<User['unit_system']>(
    user?.unit_system ?? 'imperial',
  );
  const [message, setMessage] = useState<string | null>(null);
  const [deletePassword, setDeletePassword] = useState('');
  const [deleteError, setDeleteError] = useState<string | null>(null);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    try {
      await authApi.updateMe({ display_name: displayName, timezone, unit_system: unitSystem });
      await refresh();
      setMessage('Saved.');
    } catch (err) {
      setMessage(err instanceof Error ? err.message : 'Could not save.');
    }
  }

  async function handleDelete(event: FormEvent) {
    event.preventDefault();
    if (!window.confirm('Delete your account and all of your data? This cannot be undone.')) {
      return;
    }
    try {
      await authApi.deleteAccount(deletePassword);
      await refresh(); // signed out: the app returns to the login page
      navigate('/login', { replace: true });
    } catch (err) {
      setDeleteError(err instanceof Error ? err.message : 'Could not delete the account.');
    }
  }

  return (
    <section>
      <h1>Settings</h1>
      <form className="card" onSubmit={handleSubmit}>
        <label>
          Email (used to log in, never shown to other users)
          <input value={user?.email ?? ''} disabled />
        </label>
        <label>
          Display name (optional)
          <input
            value={displayName}
            maxLength={50}
            onChange={(e) => setDisplayName(e.target.value)}
          />
        </label>
        <label>
          Units
          <select
            value={unitSystem}
            onChange={(e) => setUnitSystem(e.target.value as User['unit_system'])}
          >
            <option value="imperial">Imperial (lb, ft/in)</option>
            <option value="metric">Metric (kg, cm)</option>
          </select>
        </label>
        <label>
          Timezone (your week rolls over at Monday 00:00 in this timezone)
          <select value={timezone} onChange={(e) => setTimezone(e.target.value)}>
            {Intl.supportedValuesOf('timeZone').map((zone) => (
              <option key={zone} value={zone}>
                {zone}
              </option>
            ))}
          </select>
        </label>
        <button type="submit">Save</button>
        {message && <p className="status">{message}</p>}
      </form>

      {user?.has_completed_survey && <MealStructureCard />}

      <form className="card danger-zone" onSubmit={handleDelete}>
        <h2>Delete account</h2>
        <p className="muted">
          Permanently deletes your account, survey answers, goals, weight history, meal plans,
          custom foods and recipes.
        </p>
        <label>
          Confirm with your password
          <input
            type="password"
            autoComplete="current-password"
            required
            value={deletePassword}
            onChange={(e) => setDeletePassword(e.target.value)}
          />
        </label>
        {deleteError && (
          <p className="error" role="alert">
            {deleteError}
          </p>
        )}
        <button type="submit" className="danger">
          Delete my account
        </button>
      </form>
    </section>
  );
}

/** UC4 meal structure, changed any time without retaking the survey. */
function MealStructureCard() {
  const {
    data: info,
    setData: setInfo,
    error,
    loading,
  } = useLoad(() => surveyApi.mealStructure(), []);
  const [draft, setDraft] = useState<MealSlot[] | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [failure, setFailure] = useState<string | null>(null);

  if (loading && !info) return <Loading />;
  if (!info) return <ErrorMessage error={error} />;
  const slots = draft ?? info.meal_structure;

  async function save(structure: MealSlot[]) {
    const problem = structure.length ? structureProblem(structure) : null;
    if (problem) {
      setFailure(problem);
      return;
    }
    try {
      setInfo(await surveyApi.saveMealStructure(structure));
      setDraft(null);
      setFailure(null);
      setMessage(
        'Saved. New automatic plans use it; to apply it to this week, open the Meal Plan and press Generate week.',
      );
    } catch (err) {
      setFailure(err instanceof Error ? err.message : 'Could not save.');
    }
  }

  return (
    <div className="card" style={{ marginTop: '1rem' }}>
      <div className="row between">
        <h2 style={{ margin: 0 }}>Meal structure</h2>
        <span className={info.is_custom ? 'chip green' : 'chip'}>
          {info.is_custom ? 'Your own meals' : 'Standard day'}
        </span>
      </div>
      <p className="muted small">
        Which meals you eat, their calories, and what each is made of (for example lunch = 1-2 main
        dishes + 1-2 sides). Automatic plans follow this.
      </p>
      <MealStructureEditor
        slots={slots}
        onChange={(next) => {
          setDraft(next);
          setMessage(null);
        }}
        choices={info}
      />
      <ErrorMessage error={failure} />
      {message && <p className="status">{message}</p>}
      <div className="row" style={{ marginTop: '0.75rem' }}>
        <button type="button" disabled={!draft} onClick={() => void save(slots)}>
          Save meal structure
        </button>
        {draft && (
          <button type="button" className="secondary" onClick={() => setDraft(null)}>
            Undo changes
          </button>
        )}
        {info.is_custom && (
          <button type="button" className="ghost" onClick={() => void save([])}>
            Go back to the standard day
          </button>
        )}
      </div>
    </div>
  );
}
