import React, { createContext, useContext, useEffect, useState } from 'react';
import { apiRequest, getStoredToken, setStoredCsrfToken, setStoredToken } from '../lib/api';

export interface User {
  id: string;
  email: string;
  full_name: string;
  organization: string | null;
  role: string;
  is_verified: boolean;
  retention_days: number;
  consent_accepted_at: string | null;
  created_at: string;
}

interface AuthContextType {
  user: User | null;
  loading: boolean;
  setSession: (token: string, user: User, csrfToken?: string) => void;
  clearSession: () => void;
  refreshUser: () => Promise<void>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);

  const refreshUser = async () => {
    const token = getStoredToken();
    if (!token) {
      setUser(null);
      setLoading(false);
      return;
    }
    try {
      const u = await apiRequest<User>('/auth/me');
      setUser(u);
    } catch {
      setStoredToken(null);
      setStoredCsrfToken(null);
      setUser(null);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    refreshUser();
  }, []);

  const setSession = (token: string, u: User, csrfToken?: string) => {
    setStoredToken(token);
    if (csrfToken) setStoredCsrfToken(csrfToken);
    setUser(u);
  };

  const clearSession = () => {
    setStoredToken(null);
    setStoredCsrfToken(null);
    setUser(null);
  };

  const logout = async () => {
    try {
      await apiRequest('/auth/logout', { method: 'POST' });
    } catch {
      // ignore
    }
    clearSession();
  };

  return (
    <AuthContext.Provider value={{ user, loading, setSession, clearSession, refreshUser, logout }}>
      {children}
    </AuthContext.Provider>
  );
};

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
}
