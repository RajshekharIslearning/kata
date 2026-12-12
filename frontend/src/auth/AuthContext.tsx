import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { useNavigate } from "react-router-dom";

import { loginRequest } from "../api/auth";
import { configureApiClient } from "../api/client";
import {
  clearSession,
  loadSession,
  saveSession,
  type AuthSession,
} from "./sessionStorage";

interface AuthContextValue {
  session: AuthSession | null;
  sessionExpiredMessage: string | null;
  login: (email: string, password: string) => Promise<void>;
  logout: () => void;
  clearSessionExpiredMessage: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<AuthSession | null>(() =>
    loadSession(),
  );
  const [sessionExpiredMessage, setSessionExpiredMessage] = useState<
    string | null
  >(null);
  const tokenRef = useRef<string | null>(session?.token ?? null);
  const navigate = useNavigate();

  useEffect(() => {
    tokenRef.current = session?.token ?? null;
  }, [session]);

  const handleUnauthorized = useCallback(() => {
    clearSession();
    tokenRef.current = null;
    setSession(null);
    setSessionExpiredMessage("Your session has expired. Please sign in again.");
    navigate("/login", { replace: true });
  }, [navigate]);

  useEffect(() => {
    configureApiClient({
      getToken: () => tokenRef.current,
      onUnauthorized: handleUnauthorized,
    });
  }, [handleUnauthorized]);

  const login = useCallback(async (email: string, password: string) => {
    const res = await loginRequest(email, password);
    const next: AuthSession = { token: res.access_token, user: res.user };
    saveSession(next);
    tokenRef.current = next.token;
    setSessionExpiredMessage(null);
    setSession(next);
  }, []);

  const logout = useCallback(() => {
    clearSession();
    tokenRef.current = null;
    setSession(null);
    setSessionExpiredMessage(null);
    navigate("/login", { replace: true });
  }, [navigate]);

  const clearSessionExpiredMessage = useCallback(() => {
    setSessionExpiredMessage(null);
  }, []);

  return (
    <AuthContext.Provider
      value={{
        session,
        sessionExpiredMessage,
        login,
        logout,
        clearSessionExpiredMessage,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside AuthProvider.");
  }
  return ctx;
}
