import axios from "axios";

// Set EXPO_PUBLIC_API_URL in mobile/.env.local to use the real API (see .env.example).
export const apiClient = axios.create({
  baseURL: process.env.EXPO_PUBLIC_API_URL ?? "http://localhost:8000",
  // A sleeping staging server can need most of a minute for its first answer. Giving up early at
  // launch would lose the session: the server replaces the refresh token even if nobody is waiting.
  timeout: 60000,
});

type AccessTokenProvider = () => string | undefined;

let accessTokenProvider: AccessTokenProvider | null = null;

/**
 * The AuthProvider registers the current access token here (WBS-2.3b), so every
 * request of the app is sent as the signed-in member. Pass null after sign-out.
 */
export function setAccessTokenProvider(provider: AccessTokenProvider | null): void {
  accessTokenProvider = provider;
}

/** The signed-in member's access token, e.g. for the chat socket's first frame (WBS-6.2b). */
export function currentAccessToken(): string | undefined {
  return accessTokenProvider?.();
}

apiClient.interceptors.request.use((config) => {
  const token = accessTokenProvider?.();
  // A header set by the caller (for example the profile service) is kept.
  if (token && !config.headers.has("Authorization")) {
    config.headers.set("Authorization", `Bearer ${token}`);
  }
  return config;
});
