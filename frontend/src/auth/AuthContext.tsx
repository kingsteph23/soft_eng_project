/**
 * Who is signed in. Wrap the app in <AuthProvider>; read it anywhere with useAuth().
 * On start it fetches the CSRF cookie, then asks the backend who the user is.
 */
import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import type { ReactNode } from 'react';

import { ApiError } from '../api/client';
import { authApi } from '../api/endpoints';
import type { User } from '../api/types';
import { browserTimezone } from '../utils/timezone';

interface AuthState {
  user: User | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<User>;
  register: (email: string, password: string, dateOfBirth: string) => Promise<User>;
  logout: () => Promise<void>;
  refresh: () => Promise<void>;
}

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);

  const refresh = useCallback(async () => {
    try {
      setUser(await authApi.me());
    } catch (error) {
      if (error instanceof ApiError && (error.status === 401 || error.status === 403)) {
        setUser(null);
      } else {
        throw error;
      }
    }
  }, []);

  useEffect(() => {
    authApi
      .csrf()
      .then(refresh)
      .catch(() => setUser(null))
      .finally(() => setLoading(false));
  }, [refresh]);

  const value = useMemo<AuthState>(
    () => ({
      user,
      loading,
      refresh,
      login: async (email, password) => {
        const signedIn = await authApi.login(email, password);
        setUser(signedIn);
        return signedIn;
      },
      register: async (email, password, dateOfBirth) => {
        const created = await authApi.register(email, password, dateOfBirth, browserTimezone());
        setUser(created);
        return created;
      },
      logout: async () => {
        await authApi.logout();
        setUser(null);
        await authApi.csrf(); // Django issues a fresh CSRF token after logout
      },
    }),
    [user, loading, refresh],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

// eslint-disable-next-line react-refresh/only-export-components
export function useAuth(): AuthState {
  const context = useContext(AuthContext);
  if (!context) throw new Error('useAuth must be used inside <AuthProvider>');
  return context;
}
