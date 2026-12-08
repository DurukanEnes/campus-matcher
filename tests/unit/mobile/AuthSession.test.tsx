import { act, render, screen } from "@testing-library/react-native";
import { Text } from "react-native";
import { AuthProvider, useAuth } from "../../../mobile/src/auth/AuthContext";
import { createMemorySessionStore, type SessionStore, type StoredSession } from "../../../mobile/src/auth/sessionStore";
import { AuthError, type AuthService, type AuthSession } from "../../../mobile/src/auth/types";
import { apiClient } from "../../../mobile/src/api/client";

const user = { id: 7, email: "zeynep@itu.edu.tr", displayName: "Zeynep", role: "USER" as const };
const MINUTE = 60 * 1000;

function sessionWith(n: number, expiresInMs = 15 * MINUTE): AuthSession {
  return { accessToken: `access-${n}`, refreshToken: `refresh-${n}`, expiresAt: Date.now() + expiresInMs, user };
}

function fakeService(overrides: Partial<AuthService> = {}): AuthService & { refresh: jest.Mock; logout: jest.Mock } {
  let n = 1;
  return {
    register: jest.fn(),
    verifyEmail: jest.fn(),
    resendCode: jest.fn(),
    login: jest.fn(),
    refresh: jest.fn(async () => sessionWith(++n)),
    logout: jest.fn(async () => undefined),
    ...overrides,
  } as AuthService & { refresh: jest.Mock; logout: jest.Mock };
}

function spyStore(initial: StoredSession | null = null) {
  const store = createMemorySessionStore(initial);
  return {
    store,
    save: jest.spyOn(store, "save"),
    clear: jest.spyOn(store, "clear"),
  };
}

let latest: ReturnType<typeof useAuth>;

function Probe() {
  latest = useAuth();
  const { status, session } = latest;
  if (status === "restoring") return <Text>Restoring</Text>;
  return <Text>{session ? `Signed in with ${session.accessToken}` : "Signed out"}</Text>;
}

async function renderAuth(service: AuthService, store: SessionStore) {
  await render(
    <AuthProvider service={service} store={store} mode="api">
      <Probe />
    </AuthProvider>,
  );
}

afterEach(() => {
  jest.useRealTimers();
});

describe("restoring the session at launch (FR-03)", () => {
  test("without a stored session the member is signed out", async () => {
    const service = fakeService();
    await renderAuth(service, createMemorySessionStore());

    expect(await screen.findByText("Signed out")).toBeTruthy();
    expect(service.refresh).not.toHaveBeenCalled();
  });

  test("a stored refresh token signs the member in again and the rotated token is saved", async () => {
    const service = fakeService();
    const { store, save } = spyStore({ refreshToken: "refresh-1", user });
    await renderAuth(service, store);

    expect(await screen.findByText("Signed in with access-2")).toBeTruthy();
    expect(service.refresh).toHaveBeenCalledWith("refresh-1");
    expect(save).toHaveBeenCalledWith({ refreshToken: "refresh-2", user });
  });

  test("an ended session is removed from the device", async () => {
    const service = fakeService({ refresh: jest.fn(async () => Promise.reject(new AuthError("SESSION_EXPIRED"))) });
    const { store, clear } = spyStore({ refreshToken: "old", user });
    await renderAuth(service, store);

    expect(await screen.findByText("Signed out")).toBeTruthy();
    expect(clear).toHaveBeenCalled();
    expect(await store.load()).toBeNull();
  });

  test("a suspended account is removed from the device", async () => {
    const service = fakeService({ refresh: jest.fn(async () => Promise.reject(new AuthError("ACCOUNT_SUSPENDED"))) });
    const { store } = spyStore({ refreshToken: "old", user });
    await renderAuth(service, store);

    expect(await screen.findByText("Signed out")).toBeTruthy();
    expect(await store.load()).toBeNull();
  });

  test("without a connection the stored session is kept for the next launch", async () => {
    const service = fakeService({ refresh: jest.fn(async () => Promise.reject(new AuthError("NETWORK_ERROR"))) });
    const { store } = spyStore({ refreshToken: "refresh-1", user });
    await renderAuth(service, store);

    expect(await screen.findByText("Signed out")).toBeTruthy();
    expect(await store.load()).toEqual({ refreshToken: "refresh-1", user });
  });
});

describe("signing in and out", () => {
  test("signIn keeps the session and stores only the refresh token and the user", async () => {
    const service = fakeService();
    const { store, save } = spyStore();
    await renderAuth(service, store);
    await screen.findByText("Signed out");

    await act(async () => latest.signIn(sessionWith(5)));

    expect(screen.getByText("Signed in with access-5")).toBeTruthy();
    expect(save).toHaveBeenCalledWith({ refreshToken: "refresh-5", user });
  });

  test("signOut ends the session on the server and removes it from the device", async () => {
    const service = fakeService();
    const { store } = spyStore({ refreshToken: "refresh-1", user });
    await renderAuth(service, store);
    await screen.findByText("Signed in with access-2");

    await act(async () => latest.signOut());

    expect(screen.getByText("Signed out")).toBeTruthy();
    expect(service.logout).toHaveBeenCalledWith("refresh-2");
    expect(await store.load()).toBeNull();
  });
});

describe("keeping the access token fresh", () => {
  test("the access token is refreshed a minute before it expires", async () => {
    jest.useFakeTimers();
    const service = fakeService();
    const { store } = spyStore();
    await renderAuth(service, store);
    await act(async () => latest.signIn(sessionWith(5, 15 * MINUTE)));

    await act(async () => jest.advanceTimersByTime(13 * MINUTE));
    expect(service.refresh).not.toHaveBeenCalled();

    await act(async () => jest.advanceTimersByTime(2 * MINUTE));
    expect(service.refresh).toHaveBeenCalledWith("refresh-5");
    expect(screen.getByText("Signed in with access-2")).toBeTruthy();
  });

  test("when the refresh token has ended, the member is signed out", async () => {
    jest.useFakeTimers();
    const service = fakeService({ refresh: jest.fn(async () => Promise.reject(new AuthError("SESSION_EXPIRED"))) });
    const { store } = spyStore();
    await renderAuth(service, store);
    await act(async () => latest.signIn(sessionWith(5, 2 * MINUTE)));

    await act(async () => jest.advanceTimersByTime(2 * MINUTE));

    expect(screen.getByText("Signed out")).toBeTruthy();
    expect(await store.load()).toBeNull();
  });
});

describe("API requests carry the access token", () => {
  test("the Authorization header is added while signed in and removed after sign-out", async () => {
    const service = fakeService();
    await renderAuth(service, createMemorySessionStore());
    await act(async () => latest.signIn(sessionWith(5)));

    const adapter = jest.fn(async (config) => ({ data: {}, status: 200, statusText: "OK", headers: {}, config }));
    await apiClient.get("/auth/me", { adapter });
    expect(adapter.mock.calls[0][0].headers.Authorization).toBe("Bearer access-5");

    await act(async () => latest.signOut());
    await apiClient.get("/auth/me", { adapter });
    expect(adapter.mock.calls[1][0].headers.Authorization).toBeUndefined();
  });
});
