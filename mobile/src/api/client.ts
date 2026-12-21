import axios, { isAxiosError, type InternalAxiosRequestConfig } from "axios";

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

// ---- An access token the server no longer accepts (WBS-2.3b) ------------------------------

/**
 * Given the access token the server refused, returns a token to try again with, or undefined
 * when the session has ended. The AuthProvider registers it: it refreshes the session, or signs
 * the member out when the session was revoked or the account was suspended.
 */
export type SessionRenewer = (refusedToken: string) => Promise<string | undefined>;

let sessionRenewer: SessionRenewer | null = null;

export function setSessionRenewer(renewer: SessionRenewer | null): void {
  sessionRenewer = renewer;
}

/** Asks for a new access token after the server refused `refusedToken` (e.g. the chat socket). */
export function renewSession(refusedToken: string): Promise<string | undefined> {
  return sessionRenewer ? sessionRenewer(refusedToken) : Promise.resolve(undefined);
}

/** 401 codes about the access token or its session (app/auth/dependencies.py). A wrong password
 * (INVALID_CREDENTIALS) is also a 401, but says nothing about the session. */
const SESSION_CODES = new Set(["NOT_AUTHENTICATED", "TOKEN_EXPIRED", "INVALID_TOKEN", "SESSION_REVOKED", "ACCOUNT_SUSPENDED"]);

type RetriedConfig = InternalAxiosRequestConfig & { sessionRetried?: boolean };

function bearerOf(config: InternalAxiosRequestConfig): string | undefined {
  const header = config.headers?.get?.("Authorization");
  return typeof header === "string" && header.startsWith("Bearer ") ? header.slice("Bearer ".length) : undefined;
}

// Without this, a session ended on the server (suspension, a password reset on another device)
// left every screen showing errors until the next scheduled refresh, up to 14 minutes later.
apiClient.interceptors.response.use(undefined, async (error: unknown) => {
  if (!isAxiosError(error) || error.response?.status !== 401 || !error.config) throw error;
  const config = error.config as RetriedConfig;
  const code = (error.response.data as { detail?: { code?: unknown } } | undefined)?.detail?.code;
  const refused = bearerOf(config);
  // /auth/ calls answer for themselves (the refresh call must never wait for itself).
  if (config.sessionRetried || !refused || typeof code !== "string" || !SESSION_CODES.has(code) || config.url?.startsWith("/auth/")) {
    throw error;
  }
  const token = await renewSession(refused);
  if (!token) throw error;
  config.sessionRetried = true;
  config.headers.set("Authorization", `Bearer ${token}`);
  return apiClient.request(config);
});
