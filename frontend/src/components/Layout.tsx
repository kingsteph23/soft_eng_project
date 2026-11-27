import { NavLink, Outlet, useNavigate } from 'react-router';

import { useAuth } from '../auth/AuthContext';
import { NOT_MEDICAL_ADVICE } from '../utils/health';

/** Navigation shared by every signed-in page (the "Home" hub of the state diagram). */
const NAV_ITEMS = [
  { to: '/', label: 'Home' },
  { to: '/meal-plan', label: 'Meal Plan' },
  { to: '/foods', label: 'Foods & Recipes' },
  { to: '/goals', label: 'Goals' },
  { to: '/calendar', label: 'Calendar' },
  { to: '/settings', label: 'Settings' },
];

export function Layout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  async function handleLogout() {
    await logout();
    navigate('/login');
  }

  return (
    <div className="app">
      <header className="topbar">
        <strong className="brand">Meal Prep</strong>
        <nav>
          {NAV_ITEMS.map((item) => (
            <NavLink key={item.to} to={item.to} end={item.to === '/'}>
              {item.label}
            </NavLink>
          ))}
        </nav>
        <div className="account">
          <span>{user?.email}</span>
          <button type="button" onClick={handleLogout}>
            Log out
          </button>
        </div>
      </header>
      <main className="page">
        <Outlet />
      </main>
      <footer className="page muted small">{NOT_MEDICAL_ADVICE}</footer>
    </div>
  );
}
