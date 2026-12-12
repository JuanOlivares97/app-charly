import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';

import { api, clearTokens, loadTokens, saveTokens, setLoggedOutHandler, type Profile } from './api';
import { queryClient } from './query';
import { registerForPush, unregisterPush } from './push';

type AuthState = {
  ready: boolean;
  profile: Profile | null;
  welcomePoints: number;
  login: (email: string, password: string) => Promise<void>;
  register: (data: Record<string, unknown>) => Promise<void>;
  logout: () => Promise<void>;
  refreshProfile: () => Promise<void>;
  setProfile: (p: Profile) => void;
  clearWelcome: () => void;
};

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [ready, setReady] = useState(false);
  const [profile, setProfile] = useState<Profile | null>(null);
  const [welcomePoints, setWelcomePoints] = useState(0);

  const refreshProfile = useCallback(async () => {
    setProfile(await api<Profile>('/me'));
  }, []);

  useEffect(() => {
    setLoggedOutHandler(() => {
      queryClient.clear();
      setProfile(null);
    });
    (async () => {
      try {
        if (await loadTokens()) await refreshProfile();
      } catch {
        setProfile(null);
      } finally {
        setReady(true);
      }
    })();
  }, [refreshProfile]);

  useEffect(() => {
    if (profile) registerForPush().catch(() => {});
  }, [profile?.id]); // eslint-disable-line react-hooks/exhaustive-deps

  const value = useMemo<AuthState>(
    () => ({
      ready,
      profile,
      welcomePoints,
      login: async (email, password) => {
        const t = await api('/auth/login', { method: 'POST', body: { email, password }, auth: false });
        await saveTokens(t);
        await refreshProfile();
      },
      register: async (data) => {
        const t = await api('/auth/register', { method: 'POST', body: data, auth: false });
        await saveTokens(t);
        setWelcomePoints(t.welcome_points ?? 0);
        await refreshProfile();
      },
      logout: async () => {
        await unregisterPush().catch(() => {});
        await clearTokens();
        queryClient.clear(); // que la próxima cuenta no vea las compras de esta
        setProfile(null);
      },
      refreshProfile,
      setProfile,
      clearWelcome: () => setWelcomePoints(0),
    }),
    [ready, profile, welcomePoints, refreshProfile],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth fuera de AuthProvider');
  return ctx;
}
