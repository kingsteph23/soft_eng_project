import { Link } from 'react-router';

import { useAuth } from '../auth/AuthContext';

/** The "Home" hub of the state diagram: every major feature is reached from here. */
export function HomePage() {
  const { user } = useAuth();

  return (
    <section>
      <h1>Welcome{user?.display_name ? `, ${user.display_name}` : ''}</h1>
      {!user?.has_completed_survey && (
        <p className="status">
          You have not taken the dietary survey yet. <Link to="/survey">Take it now</Link>
        </p>
      )}
      <div className="tiles">
        <Link to="/meal-plan">Meal Plan</Link>
        <Link to="/foods">Foods &amp; Recipes</Link>
        <Link to="/goals">Goals &amp; Progress</Link>
        <Link to="/calendar">Progress Calendar</Link>
        <Link to="/survey">Retake Survey</Link>
        <Link to="/settings">Settings</Link>
      </div>
    </section>
  );
}
