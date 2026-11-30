/** UC11 View Progress Calendar: every day since you joined, complete (food checked off) or not. */
import { progressApi } from '../api/endpoints';
import { useAuth } from '../auth/AuthContext';
import { ErrorMessage, Loading, useLoad } from '../components/ui';
import { DAY_NAMES, formatDate, todayIn, weekdayIndex } from '../utils/format';

export function CalendarPage() {
  const { user } = useAuth();
  const today = todayIn(user?.timezone ?? 'America/New_York');
  const { data, error, loading } = useLoad(() => progressApi.calendar(), []);

  if (loading && !data) return <Loading />;
  if (!data) return <ErrorMessage error={error ?? 'Could not load the calendar.'} />;

  const complete = new Set(data.days.filter((d) => d.complete).map((d) => d.date));
  const tracked = new Set(data.days.map((d) => d.date));
  const doneCount = complete.size;

  // Current streak counts back from today (today still counts as open until checked off).
  let streak = 0;
  for (const day of [...data.days].reverse()) {
    if (day.complete) streak++;
    else if (day.date !== today) break;
  }
  let longest = 0;
  let run = 0;
  for (const day of data.days) {
    run = day.complete ? run + 1 : 0;
    longest = Math.max(longest, run);
  }

  // Group the days by month for display.
  const months = new Set(data.days.map((day) => day.date.slice(0, 7)));

  return (
    <section>
      <div className="page-header">
        <div>
          <h1>Progress calendar</h1>
          <p className="muted">
            A day is complete when you check off at least one food you ate. Since{' '}
            {formatDate(data.account_created_on, {
              month: 'long',
              day: 'numeric',
              year: 'numeric',
            })}
            .
          </p>
        </div>
      </div>
      <div className="grid-3" style={{ marginBottom: '1rem' }}>
        <div className="card tight stat">
          <span className="label">Current streak</span>
          <span className="value">
            {streak} <span className="unit">day{streak === 1 ? '' : 's'}</span>
          </span>
        </div>
        <div className="card tight stat">
          <span className="label">Longest streak</span>
          <span className="value">
            {longest} <span className="unit">days</span>
          </span>
        </div>
        <div className="card tight stat">
          <span className="label">Days completed</span>
          <span className="value">
            {doneCount} <span className="unit">of {data.days.length}</span>
          </span>
        </div>
      </div>
      <div className="grid-2">
        {[...months.keys()].reverse().map((month) => {
          const first = `${month}-01`;
          const lead = weekdayIndex(first);
          const daysInMonth = new Date(
            Number(month.slice(0, 4)),
            Number(month.slice(5, 7)),
            0,
          ).getDate();
          return (
            <div className="card" key={month}>
              <h2>{formatDate(first, { month: 'long', year: 'numeric' })}</h2>
              <div className="calendar">
                {DAY_NAMES.map((name) => (
                  <span className="dow" key={name}>
                    {name.slice(0, 2)}
                  </span>
                ))}
                {Array.from({ length: lead }, (_, i) => (
                  <span key={`lead-${i}`} />
                ))}
                {Array.from({ length: daysInMonth }, (_, i) => {
                  const date = `${month}-${String(i + 1).padStart(2, '0')}`;
                  const cls = complete.has(date)
                    ? 'complete'
                    : tracked.has(date) && date !== today
                      ? 'tracked'
                      : '';
                  return (
                    <span
                      key={date}
                      className={`day ${cls}${date === today ? ' today' : ''}`}
                      title={
                        complete.has(date) ? 'Complete' : tracked.has(date) ? 'Not completed' : ''
                      }
                    >
                      {i + 1}
                    </span>
                  );
                })}
              </div>
            </div>
          );
        })}
      </div>
      <p className="muted small" style={{ marginTop: '1rem' }}>
        <span className="dot" style={{ background: 'var(--accent)' }} />
        Complete
        <span
          className="dot"
          style={{
            background: 'var(--error-soft)',
            marginLeft: '1rem',
            border: '1px solid var(--error)',
          }}
        />
        Missed
        <span
          className="dot"
          style={{
            background: 'var(--surface-2)',
            marginLeft: '1rem',
            border: '1px solid var(--border)',
          }}
        />
        Before you joined / future
      </p>
    </section>
  );
}
