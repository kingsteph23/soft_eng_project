/** UC1 Register and UC2 Log In. Fully working. Registration is 18+ only. */
import { useState } from 'react';
import type { FormEvent } from 'react';
import { Link, Navigate, useLocation } from 'react-router';

import { useAuth } from '../auth/AuthContext';
import { Brand } from '../components/Layout';
import { MINIMUM_AGE, NOT_MEDICAL_ADVICE, latestAdultBirthDate } from '../utils/health';

function AuthForm({ mode }: { mode: 'login' | 'register' }) {
  const { user, login, register } = useAuth();
  const location = useLocation();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [dateOfBirth, setDateOfBirth] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  // Once signed in (just now, or already), leave this page. State diagram "First Time":
  // first-time users go to the survey, returning users back where they were or to Home.
  if (user) {
    const from = (location.state as { from?: string } | null)?.from;
    return <Navigate to={user.has_completed_survey ? (from ?? '/') : '/survey'} replace />;
  }

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      // On success the user is stored, this form re-renders, and the redirect above runs.
      await (mode === 'login' ? login(email, password) : register(email, password, dateOfBirth));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Something went wrong.');
      setSubmitting(false);
    }
  }

  const isLogin = mode === 'login';
  return (
    <main className="auth-page">
      <form className="card" onSubmit={handleSubmit}>
        <Brand />
        <h1>{isLogin ? 'Log in' : 'Create an account'}</h1>
        <label>
          Email
          <input
            type="email"
            autoComplete="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />
        </label>
        <label>
          Password
          <input
            type="password"
            autoComplete={isLogin ? 'current-password' : 'new-password'}
            required
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
        </label>
        {!isLogin && (
          <label>
            Date of birth (you must be {MINIMUM_AGE} or older)
            <input
              type="date"
              autoComplete="bday"
              required
              max={latestAdultBirthDate()}
              value={dateOfBirth}
              onChange={(e) => setDateOfBirth(e.target.value)}
            />
          </label>
        )}
        {error && (
          <p className="error" role="alert">
            {error}
          </p>
        )}
        <button type="submit" disabled={submitting}>
          {submitting ? 'Please wait…' : isLogin ? 'Log in' : 'Register'}
        </button>
        <p className="muted">
          {isLogin ? (
            <>
              New here? <Link to="/register">Create an account</Link>
              <br />
              <Link to="/forgot-password">Forgot your password?</Link>
            </>
          ) : (
            <>
              Already registered? <Link to="/login">Log in</Link>
            </>
          )}
        </p>
        {!isLogin && <p className="muted small">{NOT_MEDICAL_ADVICE}</p>}
      </form>
    </main>
  );
}

export function LoginPage() {
  return <AuthForm mode="login" />;
}

export function RegisterPage() {
  return <AuthForm mode="register" />;
}
