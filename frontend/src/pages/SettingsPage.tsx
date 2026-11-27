/** Settings: display name, timezone, units, delete account. Working (PATCH /api/auth/me/). */
import { useState } from 'react';
import type { FormEvent } from 'react';
import { useNavigate } from 'react-router';

import { authApi } from '../api/endpoints';
import type { User } from '../api/types';
import { useAuth } from '../auth/AuthContext';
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
