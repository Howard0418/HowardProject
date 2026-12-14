import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { apiClient, setCsrfToken } from "../services/apiClient";
import type { AuthStatus, EnvironmentMode } from "../services/types";

interface AuthContextValue {
  loading: boolean;
  initialized: boolean;
  authenticated: boolean;
  username: string | null;
  environment: EnvironmentMode;
  error: string | null;
  refreshStatus: () => Promise<void>;
  setupOwner: (username: string, password: string) => Promise<void>;
  login: (username: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [loading, setLoading] = useState(true);
  const [status, setStatus] = useState<AuthStatus>({
    initialized: false,
    authenticated: false,
    username: null,
    csrf_token: null,
    environment: "mock"
  });
  const [error, setError] = useState<string | null>(null);

  const refreshStatus = useCallback(async () => {
    setLoading(true);
    try {
      const res = await apiClient.get<AuthStatus>("/api/v1/auth/status");
      setStatus(res.data);
      setCsrfToken(res.data.csrf_token);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "無法連線至 IMS 後端服務");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refreshStatus();
  }, [refreshStatus]);

  const setupOwner = async (username: string, password: string) => {
    setError(null);
    const res = await apiClient.post<AuthStatus>("/api/v1/auth/setup", { username, password });
    setCsrfToken(res.data.csrf_token);
    setStatus({ ...res.data, environment: res.meta.environment });
  };

  const login = async (username: string, password: string) => {
    setError(null);
    const res = await apiClient.post<AuthStatus>("/api/v1/auth/login", { username, password });
    setCsrfToken(res.data.csrf_token);
    setStatus({ ...res.data, initialized: true, environment: res.meta.environment });
  };

  const logout = async () => {
    try {
      await apiClient.post("/api/v1/auth/logout");
    } finally {
      setCsrfToken(null);
      setStatus((prev) => ({
        ...prev,
        authenticated: false,
        username: null,
        csrf_token: null
      }));
    }
  };

  return (
    <AuthContext.Provider
      value={{
        loading,
        initialized: status.initialized,
        authenticated: status.authenticated,
        username: status.username,
        environment: status.environment,
        error,
        refreshStatus,
        setupOwner,
        login,
        logout
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}
