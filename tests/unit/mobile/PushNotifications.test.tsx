import { act, render } from "@testing-library/react-native";
import { PushNotifications } from "../../../mobile/src/notifications/PushNotifications";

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

test("after sign-out a tapped notification doesn't open a member's screen", async () => {
  expect(await tapWith(null)).not.toHaveBeenCalled();
});
