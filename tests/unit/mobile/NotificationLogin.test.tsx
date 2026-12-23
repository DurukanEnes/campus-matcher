import { act, fireEvent, render, screen } from "@testing-library/react-native";
import { createMockAuthService, DEMO_ACCOUNT } from "../../../mobile/src/auth/mockAuthService";
import { createMemorySessionStore } from "../../../mobile/src/auth/sessionStore";
import AppNavigator from "../../../mobile/src/navigation/AppNavigator";

// UC-10 A1 with the real navigation: only the push source and two screens are replaced.

let mockTap: (data: Record<string, unknown>) => void = () => undefined;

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

jest.mock("../../../mobile/src/screens/HomeScreen", () => {
  const { Text } = jest.requireActual("react-native");
  return { __esModule: true, default: () => <Text>Home screen</Text> };
});
jest.mock("../../../mobile/src/screens/RequestsScreen", () => {
  const { Text } = jest.requireActual("react-native");
  const { useRoute } = jest.requireActual("@react-navigation/native");
  return { __esModule: true, default: () => <Text>Requests screen {useRoute().params?.tab}</Text> };
});

test("a notification tapped while signed out opens the login, then its screen", async () => {
  await render(<AppNavigator authService={createMockAuthService()} sessionStore={createMemorySessionStore()} />);
  await screen.findByText(/a good hello/);

  await act(async () => mockTap({ type: "JOIN_REQUEST" }));
  await fireEvent.changeText(await screen.findByLabelText("İTÜ e-mail"), DEMO_ACCOUNT.email);
  await fireEvent.changeText(screen.getByLabelText("Password"), DEMO_ACCOUNT.password);
  await fireEvent.press(screen.getByRole("button", { name: "Log in" }));

  expect(await screen.findByText("Requests screen Incoming")).toBeTruthy();
});
