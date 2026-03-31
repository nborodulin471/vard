import type { AuthTokenResponse, AuthUser, LoginPayload, RegisterPayload } from "../types/auth";
import { apiGet, apiPost } from "./http";

export const registerRequest = async (payload: RegisterPayload): Promise<AuthTokenResponse> => {
  return apiPost<AuthTokenResponse, RegisterPayload>("/api/v1/auth/register", payload);
};

export const loginRequest = async (payload: LoginPayload): Promise<AuthTokenResponse> => {
  return apiPost<AuthTokenResponse, LoginPayload>("/api/v1/auth/login", payload);
};

export const getMeRequest = async (): Promise<AuthUser> => {
  return apiGet<AuthUser>("/api/v1/auth/me");
};
