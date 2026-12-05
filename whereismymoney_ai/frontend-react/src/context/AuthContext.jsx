import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import {
  changePassword as apiChangePassword,
  clearAuthTokens,
  forgotPassword as apiForgotPassword,
  loginUser,
  logoutUser,
  refreshSession,
  registerUser,
  resetPassword as apiResetPassword,
  setAuthTokens,
  setSessionExpiredHandler,
} from '../services/api';
import { useToast } from './ToastContext';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const { showToast } = useToast();
  const [user, setUser] = useState(null);
  const [authLoading, setAuthLoading] = useState(true);

  useEffect(() => {
    setSessionExpiredHandler(() => {
      setUser(null);
      clearAuthTokens();
      showToast('warning', 'Session expired', 'Please sign in again to continue.');
    });
  }, [showToast]);

  useEffect(() => {
    const hasCsrfCookie =
      typeof document !== 'undefined' &&
      document.cookie.split('; ').some((row) => row.startsWith('wimm_csrf_token='));
    if (!hasCsrfCookie) {
      setAuthLoading(false);
      return undefined;
    }

    let active = true;
    // Restore session using HttpOnly refresh cookie + CSRF cookie if present
    refreshSession()
      .then((data) => {
        if (active && data?.user) {
          setUser(data.user);
        }
      })
      .catch(() => {
        if (active) {
          clearAuthTokens();
          setUser(null);
        }
      })
      .finally(() => {
        if (active) setAuthLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const login = useCallback(async (email, password) => {
    const data = await loginUser({ email, password });
    setAuthTokens({ accessToken: data.access_token, csrfToken: data.csrf_token });
    setUser(data.user);
    return data.user;
  }, []);

  const register = useCallback(async (payload) => {
    const data = await registerUser(payload);
    setAuthTokens({ accessToken: data.access_token, csrfToken: data.csrf_token });
    setUser(data.user);
    return data.user;
  }, []);

  const logout = useCallback(async () => {
    try {
      await logoutUser();
    } catch {
      // Clear local state even if backend session was already invalidated
    } finally {
      clearAuthTokens();
      setUser(null);
    }
  }, []);

  const changePassword = useCallback(async (payload) => {
    const data = await apiChangePassword(payload);
    setAuthTokens({ accessToken: data.access_token, csrfToken: data.csrf_token });
    if (data.user) setUser(data.user);
    return data;
  }, []);

  const forgotPassword = useCallback(async (email) => apiForgotPassword({ email }), []);
  const resetPassword = useCallback(async (payload) => apiResetPassword(payload), []);

  return (
    <AuthContext.Provider
      value={{
        user,
        isAuthenticated: Boolean(user),
        authLoading,
        login,
        register,
        logout,
        changePassword,
        forgotPassword,
        resetPassword,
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
