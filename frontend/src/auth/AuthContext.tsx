import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { getMeRequest, loginRequest, registerRequest } from "../api/authApi";
import { readStoredAuthToken, storeAuthToken } from "./tokenStorage";
import type { AuthTokenResponse, AuthUser, LoginPayload, RegisterPayload } from "../types/auth";

interface AuthContextValue {
  user: AuthUser | null;
  token: string | null;
  isLoading: boolean;
  isAuthenticated: boolean;
  login: (payload: LoginPayload) => Promise<void>;
  register: (payload: RegisterPayload) => Promise<void>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

const applyAuthResponse = (
  response: AuthTokenResponse,
  setToken: (token: string | null) => void,
  setUser: (user: AuthUser | null) => void,
): void => {
  setToken(response.access_token);
  setUser(response.user);
  storeAuthToken(response.access_token);
};

export const AuthProvider = ({ children }: { children: ReactNode }): JSX.Element => {
  const [token, setToken] = useState<string | null>(() => readStoredAuthToken());
  const [user, setUser] = useState<AuthUser | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    if (!token) {
      setUser(null);
      setIsLoading(false);
      return;
    }

    let isActive = true;
    setIsLoading(true);
    void getMeRequest()
      .then((me) => {
        if (!isActive) {
          return;
        }
        setUser(me);
      })
      .catch(() => {
        if (!isActive) {
          return;
        }
        setToken(null);
        setUser(null);
        storeAuthToken(null);
      })
      .finally(() => {
        if (!isActive) {
          return;
        }
        setIsLoading(false);
      });

    return () => {
      isActive = false;
    };
  }, [token]);

  const login = async (payload: LoginPayload): Promise<void> => {
    const response = await loginRequest(payload);
    applyAuthResponse(response, setToken, setUser);
  };

  const register = async (payload: RegisterPayload): Promise<void> => {
    const response = await registerRequest(payload);
    applyAuthResponse(response, setToken, setUser);
  };

  const logout = (): void => {
    setToken(null);
    setUser(null);
    storeAuthToken(null);
  };

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      token,
      isLoading,
      isAuthenticated: Boolean(token && user),
      login,
      register,
      logout,
    }),
    [isLoading, token, user],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
};

export const useAuth = (): AuthContextValue => {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used inside AuthProvider");
  }
  return context;
};
