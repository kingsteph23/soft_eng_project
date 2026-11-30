/** "Forgot password?": ask for a reset link by email, then set a new password from the link. */
import { useState } from 'react';
import type { FormEvent } from 'react';
import { Link, useSearchParams } from 'react-router';

import { authApi } from '../api/endpoints';
import { Brand } from '../components/Layout';
import { ErrorMessage } from '../components/ui';

export function ForgotPasswordPage() {
  const [email, setEmail] = useState('');
  const [sent, setSent] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [sending, setSending] = useState(false);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setSending(true);
    try {
      await authApi.requestPasswordReset(email);
      setSent(true);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Something went wrong.');
    } finally {
      setSending(false);
    }
  }

  return (
    <main className="auth-page">
      <form className="card" onSubmit={handleSubmit}>
        <Brand />
        <h1>Reset your password</h1>
        {sent ? (
          <p className="status" role="status">
            If an account uses {email}, we sent it a link to choose a new password. The link works
            for 2 hours. Check your spam folder if you don&apos;t see it.
          </p>
        ) : (
          <>
            <p className="muted">Enter your account&apos;s email and we&apos;ll send you a link.</p>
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
            <ErrorMessage error={error} />
            <button type="submit" disabled={sending}>
              {sending ? 'Sending…' : 'Send reset link'}
            </button>
          </>
        )}
        <p className="muted" style={{ marginTop: '1rem' }}>
          <Link to="/login">Back to log in</Link>
        </p>
      </form>
    </main>
  );
}

export function ResetPasswordPage() {
  const [params] = useSearchParams();
  const uid = params.get('uid') ?? '';
  const token = params.get('token') ?? '';
  const [password, setPassword] = useState('');
  const [confirm, setConfirm] = useState('');
  const [done, setDone] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    if (password !== confirm) {
      setError('The two passwords are different.');
      return;
    }
    try {
      await authApi.confirmPasswordReset(uid, token, password);
      setDone(true);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not reset the password.');
    }
  }

  return (
    <main className="auth-page">
      <form className="card" onSubmit={handleSubmit}>
        <Brand />
        <h1>Choose a new password</h1>
        {!uid || !token ? (
          <p className="status error">
            This link is incomplete. <Link to="/forgot-password">Ask for a new one</Link>.
          </p>
        ) : done ? (
          <p className="status" role="status">
            Your password was changed. <Link to="/login">Log in</Link> with your new password.
          </p>
        ) : (
          <>
            <label>
              New password
              <input
                type="password"
                autoComplete="new-password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />
              <span className="hint">At least 8 characters, not a common password.</span>
            </label>
            <label>
              Repeat the new password
              <input
                type="password"
                autoComplete="new-password"
                required
                value={confirm}
                onChange={(e) => setConfirm(e.target.value)}
              />
            </label>
            <ErrorMessage error={error} />
            <button type="submit">Save new password</button>
          </>
        )}
      </form>
    </main>
  );
}
