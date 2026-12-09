import { createSecureSessionStore, SESSION_KEY } from "../../../mobile/src/auth/sessionStore";

const user = { id: 7, email: "zeynep@itu.edu.tr", displayName: "Zeynep", role: "USER" as const };

function fakeSecureStore() {
  const values = new Map<string, string>();
  return {
    values,
    getItemAsync: jest.fn(async (key: string) => values.get(key) ?? null),
    setItemAsync: jest.fn(async (key: string, value: string) => {
      values.set(key, value);
    }),
    deleteItemAsync: jest.fn(async (key: string) => {
      values.delete(key);
    }),
  };
}

test("a saved session is read back after a restart", async () => {
  const secure = fakeSecureStore();
  await createSecureSessionStore(secure).save({ refreshToken: "refresh-1", user });

  expect(await createSecureSessionStore(secure).load()).toEqual({ refreshToken: "refresh-1", user });
});

test("only the refresh token and the user are written to secure storage", async () => {
  const secure = fakeSecureStore();
  await createSecureSessionStore(secure).save({ refreshToken: "refresh-1", user });

  expect(JSON.parse(secure.values.get(SESSION_KEY)!)).toEqual({ refreshToken: "refresh-1", user });
});

test("clear removes the session", async () => {
  const secure = fakeSecureStore();
  const store = createSecureSessionStore(secure);
  await store.save({ refreshToken: "refresh-1", user });
  await store.clear();

  expect(await store.load()).toBeNull();
});

test("a damaged value is treated as no session and removed", async () => {
  const secure = fakeSecureStore();
  secure.values.set(SESSION_KEY, "{not json");

  expect(await createSecureSessionStore(secure).load()).toBeNull();
  expect(secure.values.has(SESSION_KEY)).toBe(false);
});

test("a value without a refresh token is treated as no session", async () => {
  const secure = fakeSecureStore();
  secure.values.set(SESSION_KEY, JSON.stringify({ user }));

  expect(await createSecureSessionStore(secure).load()).toBeNull();
});

test("a storage failure does not break the app", async () => {
  const secure = fakeSecureStore();
  secure.getItemAsync.mockRejectedValue(new Error("keychain unavailable"));
  secure.setItemAsync.mockRejectedValue(new Error("keychain unavailable"));
  const store = createSecureSessionStore(secure);

  await expect(store.load()).resolves.toBeNull();
  await expect(store.save({ refreshToken: "refresh-1", user })).resolves.toBeUndefined();
});
