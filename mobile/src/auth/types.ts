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
  | "LOGIN_LOCKED"
  | "RATE_LIMITED"
  | "REGISTRATION_CHANGED"
  | "EMAIL_NOT_VERIFIED"
  | "ACCOUNT_SUSPENDED"
  | "SESSION_EXPIRED"
  | "NETWORK_ERROR"
  | "UNKNOWN";

export class AuthError extends Error {
  readonly code: AuthErrorCode;
  /** Seconds to wait before asking again (CODE_RATE_LIMITED, LOGIN_LOCKED, RATE_LIMITED; from Retry-After). */
  readonly retryAfterSeconds?: number;
  /** ACCOUNT_SUSPENDED: ISO time of the end, null for a permanent suspension, undefined when not known. */
  readonly suspendedUntil?: string | null;

  constructor(code: AuthErrorCode, options: { retryAfterSeconds?: number; suspendedUntil?: string | null } = {}) {
    super(code);
    this.name = "AuthError";
    this.code = code;
    this.retryAfterSeconds = options.retryAfterSeconds;
    this.suspendedUntil = options.suspendedUntil;
  }
}

export interface AuthService {
  register(input: RegistrationInput): Promise<{ email: string }>;
  /** The password is the one the member registered with: the code alone does not activate an account. */
  verifyEmail(email: string, code: string, password: string): Promise<AuthSession>;
  resendCode(email: string): Promise<void>;
  login(email: string, password: string): Promise<AuthSession>;
  /** Exchanges a refresh token for a new session; the old refresh token stops working. */
  refresh(refreshToken: string): Promise<AuthSession>;
  /** Ends the session on the server. Never throws. */
  logout(refreshToken: string): Promise<void>;
  /** FR-24: e-mails a reset code. Unknown addresses get the same answer, so accounts are not revealed. */
  requestPasswordReset(email: string): Promise<void>;
  /** FR-24: sets the new password with the code; every session of the member ends. */
  confirmPasswordReset(email: string, code: string, newPassword: string): Promise<void>;
  /** FR-25: deletes the signed-in member's account; the password confirms it. */
  deleteAccount(user: AuthUser, password: string): Promise<void>;
}
