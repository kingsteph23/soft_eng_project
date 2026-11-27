import { Navigate, Outlet, useLocation } from 'react-router';

import { useAuth } from './AuthContext';

/** Pages inside this route need a signed-in user; others are sent to the login page. */
export function RequireAuth() {
  const { user, loading } = useAuth();
  const location = useLocation();

  if (loading) return <p className="page">Loading…</p>;
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  return <Outlet />;
}
