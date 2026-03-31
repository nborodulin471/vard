import { readStoredAuthToken } from "../auth/tokenStorage";
import { env } from "../config/env";

type HttpMethod = "GET" | "POST" | "PATCH" | "DELETE";

interface ApiRequestOptions {
  signal?: AbortSignal;
}

const NETWORK_ERROR_MESSAGE = "Cannot reach the server. Check that backend is running.";

const buildUrl = (path: string): string => `${env.apiBaseUrl}${path}`;

const buildAuthHeaders = (): Record<string, string> => {
  const token = readStoredAuthToken();
  if (!token) {
    return {};
  }

  return { Authorization: `Bearer ${token}` };
};

const buildJsonHeaders = (): Record<string, string> => {
  return {
    "Content-Type": "application/json",
    ...buildAuthHeaders(),
  };
};

const normalizeErrorDetail = (detail: unknown): string | null => {
  if (typeof detail === "string" && detail.trim().length > 0) {
    return detail.trim();
  }

  if (Array.isArray(detail) && detail.length > 0) {
    const first = detail[0];
    if (typeof first === "string") {
      return first;
    }
    if (first && typeof first === "object" && "msg" in first && typeof first.msg === "string") {
      return first.msg;
    }
  }

  if (detail && typeof detail === "object" && "msg" in detail && typeof detail.msg === "string") {
    return detail.msg;
  }

  return null;
};

const buildHttpErrorMessage = async (method: HttpMethod, path: string, response: Response): Promise<string> => {
  const fallback = `${method} ${path} failed with status ${response.status}`;
  const contentType = response.headers.get("content-type") ?? "";
  if (!contentType.includes("application/json")) {
    return fallback;
  }

  try {
    const payload = (await response.json()) as { detail?: unknown };
    return normalizeErrorDetail(payload.detail) ?? fallback;
  } catch {
    return fallback;
  }
};

const parseJsonResponse = async <TResponse>(response: Response): Promise<TResponse> => {
  if (response.status === 204) {
    return undefined as TResponse;
  }

  return (await response.json()) as TResponse;
};

const performRequest = async (input: string, init: RequestInit): Promise<Response> => {
  try {
    return await fetch(input, init);
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") {
      throw error;
    }

    throw new Error(NETWORK_ERROR_MESSAGE);
  }
};

const apiRequest = async <TResponse, TPayload = undefined>(
  method: HttpMethod,
  path: string,
  payload?: TPayload,
  options?: ApiRequestOptions,
): Promise<TResponse> => {
  const requestInit: RequestInit = {
    method,
    headers: method === "GET" || method === "DELETE" ? buildAuthHeaders() : buildJsonHeaders(),
  };
  if (options?.signal) {
    requestInit.signal = options.signal;
  }

  if (payload !== undefined && method !== "GET" && method !== "DELETE") {
    requestInit.body = JSON.stringify(payload);
  }

  const response = await performRequest(buildUrl(path), requestInit);
  if (!response.ok) {
    throw new Error(await buildHttpErrorMessage(method, path, response));
  }

  return parseJsonResponse<TResponse>(response);
};

export const apiGet = async <TResponse>(path: string, options?: ApiRequestOptions): Promise<TResponse> => {
  return apiRequest<TResponse>("GET", path, undefined, options);
};

export const apiPost = async <TResponse, TPayload>(
  path: string,
  payload: TPayload,
  options?: ApiRequestOptions,
): Promise<TResponse> => {
  return apiRequest<TResponse, TPayload>("POST", path, payload, options);
};

export const apiPatch = async <TResponse, TPayload>(
  path: string,
  payload: TPayload,
  options?: ApiRequestOptions,
): Promise<TResponse> => {
  return apiRequest<TResponse, TPayload>("PATCH", path, payload, options);
};

export const apiDelete = async (path: string, options?: ApiRequestOptions): Promise<void> => {
  await apiRequest<void>("DELETE", path, undefined, options);
};

export const apiPostForm = async <TResponse>(
  path: string,
  payload: FormData,
  options?: ApiRequestOptions,
): Promise<TResponse> => {
  const requestInit: RequestInit = {
    method: "POST",
    headers: buildAuthHeaders(),
    body: payload,
  };
  if (options?.signal) {
    requestInit.signal = options.signal;
  }

  const response = await performRequest(buildUrl(path), requestInit);
  if (!response.ok) {
    throw new Error(await buildHttpErrorMessage("POST", path, response));
  }

  return parseJsonResponse<TResponse>(response);
};
