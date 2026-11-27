import { BrowserRouter, Navigate, Route, Routes } from 'react-router';

import { AuthProvider } from './auth/AuthContext';
import { RequireAuth } from './auth/RequireAuth';
import { Layout } from './components/Layout';
import { LoginPage, RegisterPage } from './pages/AuthPages';
import { CalendarPage, FoodsPage, GoalsPage, MealPlanPage, SurveyPage } from './pages/FeaturePages';
import { HomePage } from './pages/HomePage';
import { SettingsPage } from './pages/SettingsPage';

/** Screens follow the design document's state diagram. */
export function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />
          <Route element={<RequireAuth />}>
            <Route element={<Layout />}>
              <Route index element={<HomePage />} />
              <Route path="survey" element={<SurveyPage />} />
              <Route path="meal-plan" element={<MealPlanPage />} />
              <Route path="foods" element={<FoodsPage />} />
              <Route path="goals" element={<GoalsPage />} />
              <Route path="calendar" element={<CalendarPage />} />
              <Route path="settings" element={<SettingsPage />} />
            </Route>
          </Route>
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}
