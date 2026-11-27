/** Settings: name and timezone. Working (uses PATCH /api/auth/me/). */
import { useState } from 'react';
import type { FormEvent } from 'react';

import { authApi } from '../api/endpoints';
import { useAuth } from '../auth/AuthContext';
import { browserTimezone } from '../utils/timezone';

export function SettingsPage() {
  const { user, refresh } = useAuth();
  const [firstName, setFirstName] = useState(user?.first_name ?? '');
  const [timezone, setTimezone] = useState(user?.timezone ?? browserTimezone());
  const [message, setMessage] = useState<string | null>(null);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    try {
      await authApi.updateMe({ first_name: firstName, timezone });
      await refresh();
      setMessage('Saved.');
    } catch (err) {
      setMessage(err instanceof Error ? err.message : 'Could not save.');
    }
  }

  return (
    <section>
      <h1>Settings</h1>
      <form className="card" onSubmit={handleSubmit}>
        <label>
          Email
          <input value={user?.email ?? ''} disabled />
        </label>
        <label>
          First name
          <input value={firstName} onChange={(e) => setFirstName(e.target.value)} />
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
    </section>
  );
}
