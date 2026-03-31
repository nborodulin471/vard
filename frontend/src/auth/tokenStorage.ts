const AUTH_TOKEN_STORAGE_KEY = "collab_ide_auth_token";

export const readStoredAuthToken = (): string | null => {
  try {
    return window.localStorage.getItem(AUTH_TOKEN_STORAGE_KEY);
  } catch {
    return null;
  }
};

export const storeAuthToken = (token: string | null): void => {
  try {
    if (token === null) {
      window.localStorage.removeItem(AUTH_TOKEN_STORAGE_KEY);
      return;
    }
    window.localStorage.setItem(AUTH_TOKEN_STORAGE_KEY, token);
  } catch {
    // No-op for environments where storage is not available.
  }
};
