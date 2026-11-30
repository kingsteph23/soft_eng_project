import { Link, NavLink, Outlet, useNavigate } from 'react-router';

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

export function Brand() {
  return (
    <Link to="/" className="brand">
      <span className="brand-mark" aria-hidden="true">
        M
      </span>
      Meal Prep
    </Link>
  );
}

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
        <Brand />
        <nav>
          {NAV_ITEMS.map((item) => (
            <NavLink key={item.to} to={item.to} end={item.to === '/'}>
              {item.label}
            </NavLink>
          ))}
        </nav>
        <div className="account">
          <span>{user?.display_name || user?.email}</span>
          <button type="button" className="secondary small" onClick={handleLogout}>
            Log out
          </button>
        </div>
      </header>
      <main className="page">
        <Outlet />
      </main>
      <footer className="footer">{NOT_MEDICAL_ADVICE}</footer>
    </div>
  );
}
