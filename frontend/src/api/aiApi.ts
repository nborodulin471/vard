import type {
  AIAutocompleteRequest,
  AIAutocompleteResponse,
  AISuggestRequest,
  AISuggestResponse,
} from "../types/ai";
import { apiPost } from "./http";

const DEMO_SAFE_AI_ERROR_MESSAGE =
  "AI service is temporarily unavailable. Check /api/v1/ai/health.";

const toDemoSafeAiError = (error: unknown): Error => {
  if (error instanceof DOMException && error.name === "AbortError") {
    return error;
  }

  if (error instanceof Error) {
    const message = error.message.trim();
    if (!message) {
      return new Error(DEMO_SAFE_AI_ERROR_MESSAGE);
    }

    const normalized = message.toLowerCase();
    const isLowLevelNetworkError =
      normalized.includes("failed to fetch") ||
      normalized.includes("networkerror") ||
      normalized.includes("load failed");

    const isRawHttpFallbackMessage =
      normalized.startsWith("post /api/v1/ai/") || normalized.startsWith("get /api/v1/ai/");

    if (isLowLevelNetworkError || isRawHttpFallbackMessage) {
      return new Error(DEMO_SAFE_AI_ERROR_MESSAGE);
    }

    return error;
  }

  return new Error(DEMO_SAFE_AI_ERROR_MESSAGE);
};

export const suggestCellImprovement = async (payload: AISuggestRequest): Promise<AISuggestResponse> => {
  try {
    return await apiPost<AISuggestResponse, AISuggestRequest>("/api/v1/ai/suggest", payload);
  } catch (error) {
    throw toDemoSafeAiError(error);
  }
};

export const autocompleteCellSource = async (
  payload: AIAutocompleteRequest,
  signal?: AbortSignal,
): Promise<AIAutocompleteResponse> => {
  try {
    const options = signal ? { signal } : undefined;
    return await apiPost<AIAutocompleteResponse, AIAutocompleteRequest>("/api/v1/ai/autocomplete", payload, options);
  } catch (error) {
    throw toDemoSafeAiError(error);
  }
};
