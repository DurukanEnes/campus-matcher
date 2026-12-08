// Types shared by the demo (mock) and the API authentication services (WBS-2.3b).

import type { RegistrationInput } from "./validation";

export type AuthUser = {
  id: number;
  email: string;
  displayName: string;
  role: "USER" | "ADMIN";
};

export type AuthSession = {
  accessToken: string;
  /** Used to get a new access token; rotated by every refresh (WBS-2.2). */
  refreshToken?: string;
  /** Epoch milliseconds when the access token expires. */
  expiresAt?: number;
  user: AuthUser;
};

export type AuthErrorCode =
  | "INVALID_EMAIL_DOMAIN"
  | "WEAK_PASSWORD"
  | "EMAIL_TAKEN"
  | "EMAIL_UNAVAILABLE"
  | "INVALID_CODE"
  | "CODE_EXPIRED"
  | "TOO_MANY_ATTEMPTS"
  | "CODE_RATE_LIMITED"
  | "INVALID_CREDENTIALS"
  | "EMAIL_NOT_VERIFIED"
  | "ACCOUNT_SUSPENDED"
  | "SESSION_EXPIRED"
  | "NETWORK_ERROR"
  | "UNKNOWN";

export class AuthError extends Error {
  readonly code: AuthErrorCode;
  /** Seconds to wait before asking again (CODE_RATE_LIMITED, from Retry-After). */
  readonly retryAfterSeconds?: number;

  constructor(code: AuthErrorCode, options: { retryAfterSeconds?: number } = {}) {
    super(code);
    this.name = "AuthError";
    this.code = code;
    this.retryAfterSeconds = options.retryAfterSeconds;
  }
}

export interface AuthService {
  register(input: RegistrationInput): Promise<{ email: string }>;
  verifyEmail(email: string, code: string): Promise<AuthSession>;
  resendCode(email: string): Promise<void>;
  login(email: string, password: string): Promise<AuthSession>;
  /** Exchanges a refresh token for a new session; the old refresh token stops working. */
  refresh(refreshToken: string): Promise<AuthSession>;
  /** Ends the session on the server. Never throws. */
  logout(refreshToken: string): Promise<void>;
}
