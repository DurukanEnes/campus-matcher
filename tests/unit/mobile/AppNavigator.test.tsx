import { act, fireEvent, render, screen } from "@testing-library/react-native";
import { Pressable, Text } from "react-native";
import { useAuth } from "../../../mobile/src/auth/AuthContext";
import { createMockAuthService } from "../../../mobile/src/auth/mockAuthService";
import { createMemorySessionStore } from "../../../mobile/src/auth/sessionStore";
import type { AuthService } from "../../../mobile/src/auth/types";
import AppNavigator from "../../../mobile/src/navigation/AppNavigator";

const mockReset = jest.fn();

jest.mock("@react-navigation/native", () => ({
  // The ref is created when AppNavigator loads, before mockReset exists, so it calls it lazily.
  createNavigationContainerRef: () => ({ isReady: () => true, navigate: jest.fn(), reset: (...args: unknown[]) => mockReset(...args) }),
  NavigationContainer: ({ children }: { children: React.ReactNode }) => children,
  useNavigation: () => ({ navigate: jest.fn(), goBack: jest.fn(), reset: jest.fn() }),
  useRoute: () => ({ params: { activityId: "activity-library" } }),
}));

// Push handling needs native modules; it has its own tests in notifications.test.tsx.
jest.mock("../../../mobile/src/notifications/PushNotifications", () => ({
  PushNotifications: () => null,
}));

// The stack renders only its initial route, so a test sees where the app opens.
jest.mock("@react-navigation/native-stack", () => ({
  createNativeStackNavigator: () => ({
    Navigator: ({ children, initialRouteName }: { children: React.ReactNode; initialRouteName: string }) => {
      const { Children: MockChildren } = jest.requireActual("react");
      return (MockChildren.toArray(children) as React.ReactElement<{ component: React.ComponentType; name: string }>[])
        .filter((child) => child.props.name === initialRouteName)
        .map((child) => {
          const { component: Component, name } = child.props;
          return <Component key={name} />;
        });
    },
    Screen: () => null,
  }),
}));

// A small Home screen with a sign-out button; the real one has its own tests.
function MockHomeScreen() {
  const { signOut } = useAuth();
  return (
    <Pressable accessibilityRole="button" onPress={() => signOut()}>
      <Text>Home screen</Text>
      <Text>Test sign out</Text>
    </Pressable>
  );
}

jest.mock("../../../mobile/src/screens/HomeScreen", () => ({ __esModule: true, default: () => MockHomeScreen() }));

const user = { id: 1, email: "demo@itu.edu.tr", displayName: "Demo Member", role: "USER" as const };

beforeEach(() => mockReset.mockClear());

test("a signed-out member starts on the Welcome screen", async () => {
  await render(<AppNavigator authService={createMockAuthService()} sessionStore={createMemorySessionStore()} />);

  expect(await screen.findByText(/a good hello/)).toBeTruthy();
});

test("a member with a stored session opens straight on Home (FR-03)", async () => {
  const service: AuthService = {
    ...createMockAuthService(),
    refresh: async () => ({ accessToken: "a", refreshToken: "r2", expiresAt: Date.now() + 900_000, user }),
  };
  await render(
    <AppNavigator authService={service} sessionStore={createMemorySessionStore({ refreshToken: "r1", user })} />,
  );

  expect(await screen.findByText("Home screen")).toBeTruthy();
});

test("signing out returns to the Welcome screen", async () => {
  const service: AuthService = {
    ...createMockAuthService(),
    refresh: async () => ({ accessToken: "a", refreshToken: "r2", expiresAt: Date.now() + 900_000, user }),
  };
  await render(
    <AppNavigator authService={service} sessionStore={createMemorySessionStore({ refreshToken: "r1", user })} />,
  );
  await screen.findByText("Home screen");

  await act(async () => fireEvent.press(screen.getByRole("button", { name: /Test sign out/ })));

  expect(mockReset).toHaveBeenCalledWith({ index: 0, routes: [{ name: "Welcome" }] });
});
