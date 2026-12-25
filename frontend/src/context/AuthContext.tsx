import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from 'react';
import { api, getStoredTokens, saveTokens } from '../lib/api';
import type { GamificationProfile, SkillLevel, User } from '../types/api';

interface AuthContextValue {
  user: User | null;
  gamification: GamificationProfile | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (payload: {
    email: string;
    password: string;
    full_name?: string;
    skill_level?: SkillLevel;
    daily_study_minutes?: number;
  }) => Promise<void>;
  logout: () => Promise<void>;
  refreshUserStats: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [gamification, setGamification] = useState<GamificationProfile | null>(null);
  const [loading, setLoading] = useState(true);

  const refreshUserStats = useCallback(async () => {
    const tokens = getStoredTokens();
    if (!tokens?.access_token) {
      setUser(null);
      setGamification(null);
      return;
    }
    try {
      const [me, profile] = await Promise.all([api.users.me(), api.gamification.profile()]);
      setUser(me);
      setGamification(profile);
    } catch {
      saveTokens(null);
      setUser(null);
      setGamification(null);
    }
  }, []);

  useEffect(() => {
    void (async () => {
      await refreshUserStats();
      setLoading(false);
    })();
  }, [refreshUserStats]);

  const login = useCallback(
    async (email: string, password: string) => {
      const tokens = await api.auth.login({ email, password });
      saveTokens(tokens);
      await refreshUserStats();
    },
    [refreshUserStats],
  );

  const register = useCallback(
    async (payload: {
      email: string;
      password: string;
      full_name?: string;
      skill_level?: SkillLevel;
      daily_study_minutes?: number;
    }) => {
      await api.auth.register(payload);
      await login(payload.email, payload.password);
    },
    [login],
  );

  const logout = useCallback(async () => {
    const tokens = getStoredTokens();
    if (tokens?.refresh_token) {
      try {
        await api.auth.logout(tokens.refresh_token);
      } catch {
        // Ignore network errors on logout
      }
    }
    saveTokens(null);
    setUser(null);
    setGamification(null);
  }, []);

  return (
    <AuthContext.Provider
      value={{ user, gamification, loading, login, register, logout, refreshUserStats }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
}
