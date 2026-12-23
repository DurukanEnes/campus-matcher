import { act, render } from "@testing-library/react-native";
import { createRef } from "react";
import { PushNotifications, type PushNotificationsHandle } from "../../../mobile/src/notifications/PushNotifications";

let mockSession: object | null = null;
let mockTap: (data: Record<string, unknown>) => void = () => undefined;

jest.mock("../../../mobile/src/auth/AuthContext", () => ({ useAuth: () => ({ session: mockSession }) }));
jest.mock("../../../mobile/src/notifications/expoNotifications", () => ({
  showNotificationsInForeground: () => undefined,
  expoPushDeps: { isDevice: false },
  expoNotificationSource: {
    getInitialData: async () => undefined,
    subscribe: (onTap: typeof mockTap) => {
      mockTap = onTap;
      return () => undefined;
    },
  },
}));

async function tapWith(session: object | null) {
  mockSession = session;
  const navigation = { isReady: () => true, navigate: jest.fn() };
  await render(<PushNotifications navigation={navigation as never} />);
  await act(async () => mockTap({ type: "JOIN_REQUEST" }));
  return navigation.navigate;
}

test("a tapped notification opens its screen for a signed-in member", async () => {
  expect(await tapWith({})).toHaveBeenCalledWith("Requests", { tab: "Incoming" });
});

test("after sign-out a tapped notification opens the login, not a member's screen", async () => {
  const navigate = await tapWith(null);
  expect(navigate).toHaveBeenCalledTimes(1);
  expect(navigate).toHaveBeenCalledWith("Login");
});

describe("UC-10 A1: a notification tapped while signed out", () => {
  async function renderSignedOut(ready: boolean) {
    mockSession = null;
    const state = { ready };
    const navigation = { isReady: () => state.ready, navigate: jest.fn() };
    const handle = createRef<PushNotificationsHandle>();
    const ui = () => <PushNotifications navigation={navigation as never} ref={handle} />;
    const view = await render(ui());
    const setSession = async (session: object | null) => {
      mockSession = session;
      await view.rerender(ui());
    };
    return { navigate: navigation.navigate, state, handle, setSession };
  }

  test("its screen opens once, after the login", async () => {
    const { navigate, setSession } = await renderSignedOut(true);
    await act(async () => mockTap({ type: "JOIN_REQUEST" }));
    navigate.mockClear();

    await setSession({});
    expect(navigate).toHaveBeenCalledTimes(1);
    expect(navigate).toHaveBeenCalledWith("Requests", { tab: "Incoming" });

    await setSession(null);
    await setSession({});
    expect(navigate).toHaveBeenCalledTimes(1);
  });

  test("a tap that started the app leads to the login first", async () => {
    const { navigate, state, handle, setSession } = await renderSignedOut(false);
    await act(async () => mockTap({ type: "JOIN_REQUEST" }));
    expect(navigate).not.toHaveBeenCalled();

    state.ready = true;
    await act(async () => handle.current?.onNavigationReady());
    expect(navigate.mock.calls).toEqual([["Login"]]);
    await setSession({});
    expect(navigate).toHaveBeenLastCalledWith("Requests", { tab: "Incoming" });
  });
});
