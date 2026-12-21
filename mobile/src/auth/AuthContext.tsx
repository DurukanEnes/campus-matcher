import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type PropsWithChildren,
} from "react";
import { AppState } from "react-native";
import { setAccessTokenProvider, setSessionRenewer } from "../api/client";
import { createAuthSetup, defaultAuthMode, type AuthMode, type AuthSetup } from "./defaultAuth";
import { createMemorySessionStore, type SessionStore } from "./sessionStore";
import { AuthError, type AuthService, type AuthSession } from "./types";

// Session handling (FR-03, WBS-2.3b):
// - at launch, a stored refresh token is exchanged for a new session ("restoring");
// - the access token (15 minutes) is refreshed a minute before it expires;
// - an API call refused for its access token refreshes the session at once; a session the
//   server has ended (revoked, suspended account) signs the member out (see api/client.ts);
// - sign-out removes the device's push token, ends the session on the server, and removes it
//   from the device.

/** The access token is refreshed this long before it expires. */
export const REFRESH_MARGIN_MS = 60 * 1000;
/** After a failed refresh without an answer (no connection), the next try waits this long. */
export const RETRY_DELAY_MS = 30 * 1000;
/** Never refresh more often than this, even if a new token is already close to expiry. */
const MIN_REFRESH_DELAY_MS = 5 * 1000;

export type AuthStatus = "restoring" | "ready";

type AuthContextValue = {
  mode: AuthMode;
  service: AuthService;
  /** "restoring" until the stored session has been checked at launch. */
  status: AuthStatus;
  session: AuthSession | null;
  signIn: (session: AuthSession) => void;
  signOut: () => Promise<void>;
};

const AuthContext = createContext<AuthContextValue | null>(null);

/** Work done at sign-out with the access token that is ending (e.g. removing the push token). */
export type SignOutTask = (accessToken: string) => Promise<void>;

const signOutTasks = new Set<SignOutTask>();

/** Runs the task at every sign-out until the returned function is called. */
export function addSignOutTask(task: SignOutTask): () => void {
  signOutTasks.add(task);
  return () => {
    signOutTasks.delete(task);
  };
}

/** The session can no longer be used: the member has to log in again. */
function sessionHasEnded(error: unknown): boolean {
  return error instanceof AuthError && (error.code === "SESSION_EXPIRED" || error.code === "ACCOUNT_SUSPENDED");
}

type AuthProviderProps = PropsWithChildren<{
  /** Defaults to the setup chosen by EXPO_PUBLIC_API_URL (see defaultAuth.ts). */
  service?: AuthService;
  store?: SessionStore;
  mode?: AuthMode;
}>;

export function AuthProvider({ service, store, mode, children }: AuthProviderProps) {
  const [setup] = useState<AuthSetup>(() => {
    if (service) return { mode: mode ?? defaultAuthMode, service, store: store ?? createMemorySessionStore() };
    const created = createAuthSetup(mode ?? defaultAuthMode);
    return store ? { ...created, store } : created;
  });
  const [state, setState] = useState<{ status: AuthStatus; session: AuthSession | null }>({
    status: "restoring",
    session: null,
  });

  const sessionRef = useRef<AuthSession | null>(null);
  const mounted = useRef(true);
  const refreshing = useRef<Promise<void> | null>(null);
  const retryTimer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);

  const apply = useCallback((session: AuthSession | null) => {
    sessionRef.current = session;
    clearTimeout(retryTimer.current);
    if (mounted.current) setState({ status: "ready", session });
  }, []);

  const signIn = useCallback(
    (session: AuthSession) => {
      apply(session);
      if (session.refreshToken) void setup.store.save({ refreshToken: session.refreshToken, user: session.user });
    },
    [apply, setup],
  );

  const endLocally = useCallback(async () => {
    apply(null);
    await setup.store.clear();
  }, [apply, setup]);

  const signOut = useCallback(async () => {
    const current = sessionRef.current;
    const tasks = [...signOutTasks];
    await endLocally();
    // Before the logout: the tasks still need the session. A failed task does not stop the sign-out.
    if (current) await Promise.allSettled(tasks.map((task) => task(current.accessToken)));
    if (current?.refreshToken) await setup.service.logout(current.refreshToken);
  }, [endLocally, setup]);

  const refreshNow = useCallback((): Promise<void> => {
    if (refreshing.current) return refreshing.current;
    const current = sessionRef.current;
    const refreshToken = current?.refreshToken;
    if (!current || !refreshToken) return Promise.resolve();

    const run = (async () => {
      try {
        const next = await setup.service.refresh(refreshToken);
        // Signed out or signed in again meanwhile: this answer is no longer wanted.
        if (sessionRef.current === current) signIn(next);
      } catch (error) {
        if (sessionRef.current !== current) return;
        if (sessionHasEnded(error)) await endLocally();
        else retryTimer.current = setTimeout(() => void refreshNow(), RETRY_DELAY_MS);
      } finally {
        refreshing.current = null;
      }
    })();
    refreshing.current = run;
    return run;
  }, [endLocally, setup, signIn]);

  // Every API request is sent with the current access token.
  useEffect(() => {
    mounted.current = true;
    setAccessTokenProvider(() => sessionRef.current?.accessToken);
    return () => {
      mounted.current = false;
      clearTimeout(retryTimer.current);
      setAccessTokenProvider(null);
    };
  }, []);

  // A refused access token: refresh now. A session the server has ended signs the member out.
  useEffect(() => {
    setSessionRenewer(async (refused) => {
      const current = sessionRef.current;
      if (!current) return undefined;
      // Another call has already refreshed it.
      if (current.accessToken !== refused) return current.accessToken;
      await refreshNow();
      const next = sessionRef.current;
      return next && next.accessToken !== refused ? next.accessToken : undefined;
    });
    return () => setSessionRenewer(null);
  }, [refreshNow]);

  // Launch: restore the stored session once (FR-03).
  const restoreStarted = useRef(false);
  useEffect(() => {
    if (restoreStarted.current) return;
    restoreStarted.current = true;
    void (async () => {
      const stored = await setup.store.load();
      if (!stored) {
        if (sessionRef.current === null) apply(null);
        return;
      }
      try {
        const session = await setup.service.refresh(stored.refreshToken);
        signIn(session);
      } catch (error) {
        // Without a connection the stored session is kept for the next launch.
        if (sessionHasEnded(error)) await setup.store.clear();
        apply(null);
      }
    })();
  }, [apply, setup, signIn]);

  // Refresh the access token shortly before it expires.
  const { session } = state;
  useEffect(() => {
    if (!session?.refreshToken || session.expiresAt === undefined) return;
    const delay = Math.max(session.expiresAt - REFRESH_MARGIN_MS - Date.now(), MIN_REFRESH_DELAY_MS);
    const timer = setTimeout(() => void refreshNow(), delay);
    return () => clearTimeout(timer);
  }, [session, refreshNow]);

  // Timers do not run while the app is in the background; check again when it comes back.
  useEffect(() => {
    const subscription = AppState.addEventListener("change", (appState) => {
      const current = sessionRef.current;
      if (appState !== "active" || current?.expiresAt === undefined) return;
      if (current.expiresAt - REFRESH_MARGIN_MS <= Date.now()) void refreshNow();
    });
    return () => subscription.remove();
  }, [refreshNow]);

  const value = useMemo<AuthContextValue>(
    () => ({ mode: setup.mode, service: setup.service, status: state.status, session, signIn, signOut }),
    [setup, state.status, session, signIn, signOut],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const value = useContext(AuthContext);
  if (!value) throw new Error("useAuth must be used inside an AuthProvider");
  return value;
}

/** Like useAuth, but null outside an AuthProvider (screens tested on their own run in demo mode). */
export function useOptionalAuth(): AuthContextValue | null {
  return useContext(AuthContext);
}
