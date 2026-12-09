// In-memory authentication service for WBS-2.3a (UI with mock data).
// It follows the auth rules of FR-01 to FR-03 and the users / email_verifications
// tables. Since WBS-2.3b it is the demo mode of the app: it is used when no API
// address is configured (see auth/defaultAuth.ts); apiAuthService.ts talks to the API.

import { AuthError, type AuthService, type AuthSession, type AuthUser } from "./types";
import { isItuEmail, isValidPassword, normalizeEmail } from "./validation";

export { AuthError } from "./types";
export type { AuthErrorCode, AuthService, AuthSession, AuthUser } from "./types";

type StoredUser = AuthUser & { password: string; verified: boolean };
type PendingCode = { code: string; issuedAt: number; wrongAttempts: number };

// FR-02 (v1.1): a code is valid for 10 minutes and for at most 5 wrong attempts.
export const CODE_VALIDITY_MS = 10 * 60 * 1000;
export const MAX_WRONG_ATTEMPTS = 5;

// Same lifetime as the API's access tokens (app/auth/config.py).
export const ACCESS_TOKEN_TTL_MS = 15 * 60 * 1000;

export const DEMO_ACCOUNT = { email: "demo@itu.edu.tr", password: "campus123" };

export function createMockAuthService(
  options: { generateCode?: () => string; now?: () => number } = {},
): AuthService {
  const generateCode = options.generateCode ?? (() => "123456");
  const now = options.now ?? Date.now;
  const users = new Map<string, StoredUser>();
  const pendingCodes = new Map<string, PendingCode>();
  const issueCode = (email: string) =>
    pendingCodes.set(email, { code: generateCode(), issuedAt: now(), wrongAttempts: 0 });
  let nextId = 1;

  const addUser = (email: string, displayName: string, password: string, verified: boolean) => {
    const user: StoredUser = { id: nextId++, email, displayName, role: "USER", password, verified };
    users.set(email, user);
    return user;
  };

  // Refresh tokens of this app run; each refresh replaces the old one, like the API.
  const refreshTokens = new Map<string, string>();
  let nextToken = 1;

  const toSession = ({ password: _password, verified: _verified, ...user }: StoredUser): AuthSession => {
    const refreshToken = `mock-refresh-${nextToken++}`;
    refreshTokens.set(refreshToken, user.email);
    return {
      accessToken: `mock-token-${user.id}-${Date.now()}`,
      refreshToken,
      // Wall-clock time, like a real token; `now` only drives the code rules.
      expiresAt: Date.now() + ACCESS_TOKEN_TTL_MS,
      user: user satisfies AuthUser,
    };
  };

  addUser(DEMO_ACCOUNT.email, "Demo Member", DEMO_ACCOUNT.password, true);

  return {
    async register({ displayName, email, password }) {
      const normalized = normalizeEmail(email);
      if (!isItuEmail(normalized)) throw new AuthError("INVALID_EMAIL_DOMAIN");
      if (!isValidPassword(password)) throw new AuthError("WEAK_PASSWORD");
      if (users.has(normalized)) throw new AuthError("EMAIL_TAKEN");
      addUser(normalized, displayName.trim(), password, false);
      issueCode(normalized);
      return { email: normalized };
    },

    async verifyEmail(email, code) {
      const normalized = normalizeEmail(email);
      const user = users.get(normalized);
      const pending = pendingCodes.get(normalized);
      if (!user || !pending) throw new AuthError("INVALID_CODE");
      if (pending.wrongAttempts >= MAX_WRONG_ATTEMPTS) throw new AuthError("TOO_MANY_ATTEMPTS");
      if (now() - pending.issuedAt >= CODE_VALIDITY_MS) throw new AuthError("CODE_EXPIRED");
      if (pending.code !== code.trim()) {
        pending.wrongAttempts += 1;
        throw new AuthError("INVALID_CODE");
      }
      pendingCodes.delete(normalized);
      user.verified = true;
      return toSession(user);
    },

    async resendCode(email) {
      const normalized = normalizeEmail(email);
      const user = users.get(normalized);
      if (user && !user.verified) issueCode(normalized);
    },

    async login(email, password) {
      const user = users.get(normalizeEmail(email));
      if (!user || user.password !== password) throw new AuthError("INVALID_CREDENTIALS");
      if (!user.verified) throw new AuthError("EMAIL_NOT_VERIFIED");
      return toSession(user);
    },

    async refresh(refreshToken) {
      const email = refreshTokens.get(refreshToken);
      const user = email ? users.get(email) : undefined;
      if (!user) throw new AuthError("SESSION_EXPIRED");
      refreshTokens.delete(refreshToken);
      return toSession(user);
    },

    async logout(refreshToken) {
      refreshTokens.delete(refreshToken);
    },
  };
}
