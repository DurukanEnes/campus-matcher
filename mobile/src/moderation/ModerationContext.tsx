import { createContext, useContext, useMemo, type PropsWithChildren } from "react";
import { useAuth } from "../auth/AuthContext";
import { createModerationService, type ModerationService } from "./moderationService";

export type ModerationApi = {
  service: ModerationService;
  /** The signed-in member's id. */
  meId: string;
  /** From the session's role (FR-04); the admin screens check it and the API checks it again. */
  isAdmin: boolean;
};

const ModerationContext = createContext<ModerationApi | null>(null);

export function ModerationProvider({ value, children }: PropsWithChildren<{ value: ModerationApi }>) {
  return <ModerationContext.Provider value={value}>{children}</ModerationContext.Provider>;
}

/** In API mode with a signed-in member, the safety and admin screens use the moderation API. */
export function SessionModerationProvider({ children }: PropsWithChildren) {
  const { mode, session } = useAuth();
  const service = useMemo(() => createModerationService(), []);
  const user = session?.user;
  const value = useMemo(
    () => (user ? { service, meId: String(user.id), isAdmin: user.role === "ADMIN" } : null),
    [service, user],
  );
  if (mode !== "api" || !value) return <>{children}</>;
  return <ModerationProvider value={value}>{children}</ModerationProvider>;
}

/** The moderation API, or null in demo mode (the screens then use the prototype data). */
export function useModerationApi(): ModerationApi | null {
  return useContext(ModerationContext);
}
