import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { authApi } from '../api/auth';
import { officerApi } from '../api/officer';
import type { AuthTokenResponse, OfficerProfile, UserProfile, UserRole } from '../types';

interface AuthState {
  token: string | null;
  role: UserRole | null;
  user: UserProfile | OfficerProfile | null;
  isHydrating: boolean;
}

interface AuthContextValue extends AuthState {
  setSession: (auth: AuthTokenResponse) => void;
  refreshProfile: () => Promise<void>;
  logout: () => void;
  isCitizen: boolean;
  isOfficer: boolean;
  isAdmin: boolean;
}

const AuthContext = createContext<AuthContextValue | null>(null);

const TOKEN_KEY = 'slotsync_token';
const ROLE_KEY = 'slotsync_role';
const USER_KEY = 'slotsync_user';

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [state, setState] = useState<AuthState>(() => {
    try {
      const token = localStorage.getItem(TOKEN_KEY);
      const role = localStorage.getItem(ROLE_KEY) as UserRole | null;
      const rawUser = localStorage.getItem(USER_KEY);
      const user = rawUser ? (JSON.parse(rawUser) as UserProfile | OfficerProfile) : null;
      return { token, role, user, isHydrating: Boolean(token) };
    } catch {
      return { token: null, role: null, user: null, isHydrating: false };
    }
  });

  const logout = useCallback(() => {
    try {
      localStorage.removeItem(TOKEN_KEY);
      localStorage.removeItem(ROLE_KEY);
      localStorage.removeItem(USER_KEY);
    } catch {
      // ignore storage failure
    }
    setState({ token: null, role: null, user: null, isHydrating: false });
  }, []);

  const setSession = useCallback((auth: AuthTokenResponse) => {
    try {
      localStorage.setItem(TOKEN_KEY, auth.accessToken);
      localStorage.setItem(ROLE_KEY, auth.role);
      localStorage.setItem(USER_KEY, JSON.stringify(auth.user));
    } catch {
      // ignore storage failure
    }
    setState({ token: auth.accessToken, role: auth.role, user: auth.user, isHydrating: false });
  }, []);

  const refreshProfile = useCallback(async () => {
    if (!state.token || !state.role) return;
    try {
      const fresh = state.role === 'officer' ? await officerApi.getProfile() : await authApi.getMyProfile();
      localStorage.setItem(USER_KEY, JSON.stringify(fresh));
      setState((prev) => ({ ...prev, user: fresh, isHydrating: false }));
    } catch {
      logout();
    }
  }, [state.token, state.role, logout]);

  useEffect(() => {
    if (!state.token || !state.role) {
      setState((prev) => ({ ...prev, isHydrating: false }));
      return;
    }
    let active = true;
    (async () => {
      try {
        const fresh = state.role === 'officer' ? await officerApi.getProfile() : await authApi.getMyProfile();
        if (!active) return;
        localStorage.setItem(USER_KEY, JSON.stringify(fresh));
        setState((prev) => ({ ...prev, user: fresh, isHydrating: false }));
      } catch {
        if (!active) return;
        logout();
      }
    })();
    return () => {
      active = false;
    };
    // Only hydrate once per token change
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [state.token]);

  return (
    <AuthContext.Provider
      value={{
        ...state,
        setSession,
        refreshProfile,
        logout,
        isCitizen: state.role === 'citizen',
        isOfficer: state.role === 'officer',
        isAdmin: state.role === 'admin',
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used within AuthProvider');
  return ctx;
}
