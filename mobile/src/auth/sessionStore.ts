// Keeps the member signed in between app launches (FR-03, WBS-2.3b).
// Only the refresh token and the user are stored; the short-lived access token
// stays in memory and is fetched again with the refresh token at launch.

import type { AuthUser } from "./types";

export type StoredSession = { refreshToken: string; user: AuthUser };

export interface SessionStore {
  load(): Promise<StoredSession | null>;
  save(session: StoredSession): Promise<void>;
  clear(): Promise<void>;
}

/** The part of expo-secure-store this module uses (Keychain on iOS, Keystore on Android). */
export type SecureStorage = {
  getItemAsync(key: string): Promise<string | null>;
  setItemAsync(key: string, value: string): Promise<void>;
  deleteItemAsync(key: string): Promise<void>;
};

export const SESSION_KEY = "campusmatcher.session";

function parse(value: string | null): StoredSession | null {
  if (!value) return null;
  const data = JSON.parse(value) as Partial<StoredSession>;
  if (typeof data.refreshToken !== "string" || !data.refreshToken || typeof data.user?.id !== "number") return null;
  return { refreshToken: data.refreshToken, user: data.user };
}

export function createSecureSessionStore(secure: SecureStorage = require("expo-secure-store")): SessionStore {
  const remove = async () => {
    try {
      await secure.deleteItemAsync(SESSION_KEY);
    } catch {
      // Nothing more to do: the next load fails the same way and reports no session.
    }
  };

  return {
    async load() {
      let value: string | null;
      try {
        value = await secure.getItemAsync(SESSION_KEY);
      } catch {
        return null;
      }
      try {
        const session = parse(value);
        if (!session && value) await remove();
        return session;
      } catch {
        await remove();
        return null;
      }
    },

    async save(session) {
      try {
        await secure.setItemAsync(SESSION_KEY, JSON.stringify({ refreshToken: session.refreshToken, user: session.user }));
      } catch {
        // The member stays signed in for this launch; they log in again next time.
      }
    },

    clear: remove,
  };
}

/** For demo mode and tests: the session lives only as long as the app. */
export function createMemorySessionStore(initial: StoredSession | null = null): SessionStore {
  let current = initial;
  return {
    async load() {
      return current;
    },
    async save(session) {
      current = { refreshToken: session.refreshToken, user: session.user };
    },
    async clear() {
      current = null;
    },
  };
}
