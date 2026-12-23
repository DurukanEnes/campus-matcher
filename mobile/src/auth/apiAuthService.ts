// Authentication against the CampusMatcher API (WBS-2.3b): the endpoints of
// WBS-2.1 (registration, e-mail verification) and WBS-2.2 (login, refresh, logout),
// and since WBS-2.5 the password reset and login lock of WBS-2.4 and account deletion (WBS-5.4).

import { isAxiosError, type AxiosInstance } from "axios";
import { apiClient } from "../api/client";
import { AuthError, type AuthErrorCode, type AuthService, type AuthSession } from "./types";

export type AuthHttpClient = Pick<AxiosInstance, "post" | "delete">;

/** TokenResponse of the API (app/auth/schemas.py). */
type TokenResponse = {
  access_token: string;
  refresh_token: string;
  expires_in: number;
  user: { id: number; email: string; display_name: string | null; role: "USER" | "ADMIN" };
};

const KNOWN_CODES: ReadonlySet<AuthErrorCode> = new Set<AuthErrorCode>([
  "INVALID_EMAIL_DOMAIN",
  "WEAK_PASSWORD",
  "EMAIL_TAKEN",
  "EMAIL_UNAVAILABLE",
  "INVALID_CODE",
  "CODE_EXPIRED",
  "TOO_MANY_ATTEMPTS",
  "CODE_RATE_LIMITED",
  "INVALID_CREDENTIALS",
  "LOGIN_LOCKED",
  "RATE_LIMITED",
  "REGISTRATION_CHANGED",
  "EMAIL_NOT_VERIFIED",
  "ACCOUNT_SUSPENDED",
]);

function toSession(data: TokenResponse, now: number): AuthSession {
  return {
    accessToken: data.access_token,
    refreshToken: data.refresh_token,
    expiresAt: now + data.expires_in * 1000,
    user: {
      id: data.user.id,
      email: data.user.email,
      displayName: data.user.display_name || data.user.email,
      role: data.user.role,
    },
  };
}

function retryAfter(headers: unknown): number | undefined {
  const value = (headers as Record<string, unknown> | undefined)?.["retry-after"];
  const seconds = Number(value);
  return Number.isFinite(seconds) && seconds > 0 ? Math.ceil(seconds) : undefined;
}

/** Turns an Axios failure into an AuthError with the API's error code. */
export function toAuthError(error: unknown, options: { refresh?: boolean } = {}): AuthError {
  if (error instanceof AuthError) return error;
  if (!isAxiosError(error)) return new AuthError("UNKNOWN");
  const response = error.response;
  if (!response) return new AuthError("NETWORK_ERROR");

  const detail = (response.data as { detail?: unknown } | undefined)?.detail;
  const code = typeof detail === "object" && detail !== null ? (detail as { code?: unknown }).code : undefined;

  if (code === "ACCOUNT_SUSPENDED") {
    return new AuthError(code, { suspendedUntil: (detail as { suspended_until?: string | null }).suspended_until });
  }
  // An unknown, expired, or revoked refresh token: the member has to log in again.
  if (options.refresh && response.status === 401) return new AuthError("SESSION_EXPIRED");
  if (typeof code === "string" && KNOWN_CODES.has(code as AuthErrorCode)) {
    return new AuthError(code as AuthErrorCode, { retryAfterSeconds: retryAfter(response.headers) });
  }
  return new AuthError("UNKNOWN");
}

export function createApiAuthService(client: AuthHttpClient = apiClient, now: () => number = Date.now): AuthService {
  const call = async <T>(path: string, body: unknown, options: { refresh?: boolean } = {}): Promise<T> => {
    try {
      return (await client.post<T>(path, body)).data;
    } catch (error) {
      throw toAuthError(error, options);
    }
  };

  return {
    async register({ displayName, email, password }) {
      const data = await call<{ email: string }>("/auth/register", { email, password, display_name: displayName });
      return { email: data.email };
    },

    async verifyEmail(email, code, password) {
      return toSession(await call<TokenResponse>("/auth/verify-email", { email, code, password }), now());
    },

    async resendCode(email) {
      await call<void>("/auth/resend-code", { email });
    },

    async login(email, password) {
      return toSession(await call<TokenResponse>("/auth/login", { email, password }), now());
    },

    async refresh(refreshToken) {
      return toSession(await call<TokenResponse>("/auth/refresh", { refresh_token: refreshToken }, { refresh: true }), now());
    },

    async requestPasswordReset(email) {
      await call<void>("/auth/password-reset/request", { email });
    },

    async confirmPasswordReset(email, code, newPassword) {
      await call<void>("/auth/password-reset/confirm", { email, code, new_password: newPassword });
    },

    async deleteAccount(_user, password) {
      // The shared client adds the access token; a wrong password answers 401 INVALID_CREDENTIALS.
      try {
        await client.delete("/users/me", { data: { password } });
      } catch (error) {
        throw toAuthError(error);
      }
    },

    async logout(refreshToken) {
      try {
        await client.post("/auth/logout", { refresh_token: refreshToken });
      } catch {
        // The device forgets the session anyway; the server session ends on its own.
      }
    },
  };
}
