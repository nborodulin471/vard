const requiredEnv = (value: string | undefined, fallback: string): string => {
  return value && value.trim() ? value : fallback;
};

const numberEnv = (value: string | undefined, fallback: number): number => {
  if (!value || !value.trim()) {
    return fallback;
  }
  const parsed = Number(value);
  if (!Number.isFinite(parsed) || parsed <= 0) {
    return fallback;
  }
  return Math.trunc(parsed);
};

export const env = {
  apiBaseUrl: requiredEnv(import.meta.env.VITE_API_BASE_URL, "http://localhost:8000"),
  wsBaseUrl: requiredEnv(import.meta.env.VITE_WS_URL, "ws://localhost:8000/ws"),
  aiMessageMaxChars: numberEnv(import.meta.env.VITE_AI_MESSAGE_MAX_CHARS, 200),
} as const;
