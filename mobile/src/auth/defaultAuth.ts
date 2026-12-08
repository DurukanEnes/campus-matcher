// Chooses how the app signs members in (WBS-2.3b):
// - api: EXPO_PUBLIC_API_URL is set, so the app uses the CampusMatcher API and
//   keeps the session in secure storage between launches (FR-03);
// - demo: no API address, so the in-memory mock service of WBS-2.3a is used
//   (demo@itu.edu.tr / campus123) and nothing is stored on the device.

import { createApiAuthService } from "./apiAuthService";
import { createMockAuthService } from "./mockAuthService";
import { createMemorySessionStore, createSecureSessionStore, type SessionStore } from "./sessionStore";
import type { AuthService } from "./types";

export type AuthMode = "api" | "demo";

export type AuthSetup = { mode: AuthMode; service: AuthService; store: SessionStore };

export function authModeFor(apiUrl: string | undefined): AuthMode {
  return apiUrl && apiUrl.trim() ? "api" : "demo";
}

// Expo replaces process.env.EXPO_PUBLIC_* at build time, so it must be read by its full name.
export const defaultAuthMode: AuthMode = authModeFor(process.env.EXPO_PUBLIC_API_URL);

export function createAuthSetup(mode: AuthMode = defaultAuthMode): AuthSetup {
  return mode === "api"
    ? { mode, service: createApiAuthService(), store: createSecureSessionStore() }
    : { mode, service: createMockAuthService(), store: createMemorySessionStore() };
}
