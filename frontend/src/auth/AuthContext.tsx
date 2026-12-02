import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';
import { api, setUnauthorizedHandler, tokenStore } from '../api/client';
import type { Role, User } from '../api/types';

interface AuthValue {
  user: User | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<User>;
  logout: () => void;
  hasRole: (...roles: Role[]) => boolean;
}
const Ctx = createContext<AuthValue | null>(null);
const USER_KEY = 'dhara.user';

function readUser(): User | null {
  try {
    if (!tokenStore.get()) return null;
    const raw = localStorage.getItem(USER_KEY);
    return raw ? (JSON.parse(raw) as User) : null;
  } catch { return null; }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(readUser);
  const [loading, setLoading] = useState<boolean>(() => !!tokenStore.get());

  const clear = useCallback(() => {
    tokenStore.clear();
    try { localStorage.removeItem(USER_KEY); } catch { /* ignore */ }
    setUser(null);
  }, []);

  useEffect(() => {
    setUnauthorizedHandler(() => {
      clear();
      if (!window.location.pathname.startsWith('/login')) {
        window.location.assign(`/login?next=${encodeURIComponent(window.location.pathname)}`);
      }
    });
  }, [clear]);

  // validate stored token once on load
  useEffect(() => {
    if (!tokenStore.get()) { setLoading(false); return; }
    let live = true;
    api.me()
      .then((u) => { if (live) { setUser(u); try { localStorage.setItem(USER_KEY, JSON.stringify(u)); } catch { /* ignore */ } } })
      .catch(() => { if (live) clear(); })
      .finally(() => { if (live) setLoading(false); });
    return () => { live = false; };
  }, [clear]);

  const login = useCallback(async (email: string, password: string) => {
    const res = await api.login(email, password);
    tokenStore.set(res.access_token);
    try { localStorage.setItem(USER_KEY, JSON.stringify(res.user)); } catch { /* ignore */ }
    setUser(res.user);
    return res.user;
  }, []);

  const value = useMemo<AuthValue>(() => ({
    user, loading, login, logout: clear,
    hasRole: (...roles) => !!user && roles.includes(user.role),
  }), [user, loading, login, clear]);

  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useAuth(): AuthValue {
  const v = useContext(Ctx);
  if (!v) throw new Error('useAuth must be used inside AuthProvider');
  return v;
}
