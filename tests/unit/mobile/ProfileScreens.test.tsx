import { act, fireEvent, render, screen, waitFor } from "@testing-library/react-native";
import { Text } from "react-native";
import { AxiosError, type AxiosResponse, type InternalAxiosRequestConfig } from "axios";
import { AuthProvider } from "../../../mobile/src/auth/AuthContext";
import { createMockAuthService } from "../../../mobile/src/auth/mockAuthService";
import { createMemorySessionStore, type SessionStore } from "../../../mobile/src/auth/sessionStore";
import type { AuthService } from "../../../mobile/src/auth/types";
import { ProfileProvider } from "../../../mobile/src/profile/ProfileContext";
import {
  createApiProfileService,
  parseInterests,
  profileChanges,
  toProfileUpdate,
  usesProfileApi,
  validateProfileForm,
  type MyProfile,
  type ProfileResponse,
  type ProfileService,
} from "../../../mobile/src/profile/profileService";
import { PrototypeProvider, usePrototypeData } from "../../../mobile/src/prototype/PrototypeData";
import { EditProfileScreen, ProfileScreen } from "../../../mobile/src/screens/ProfileScreens";

const mockGoBack = jest.fn();

jest.mock("@react-navigation/native", () => ({
  useNavigation: () => ({ navigate: jest.fn(), goBack: mockGoBack }),
}));

beforeEach(() => mockGoBack.mockClear());

const TOKEN = "jwt-access-token";

/** A stand-in for the backend's /users/me/profile, keeping the saved profile between app launches. */
function fakeBackend(initial: Partial<ProfileResponse> = {}) {
  let stored: ProfileResponse = {
    user_id: 7,
    display_name: "Ece Yılmaz",
    faculty: "Faculty of Architecture",
    department: null,
    interests: ["Sketching"],
    activity_preferences: { categories: ["Gym"] },
    email: "ece@itu.edu.tr",
    updated_at: "2026-12-06T09:00:00Z",
    ...initial,
  };
  const ok = (data: ProfileResponse) => Promise.resolve({ data } as AxiosResponse<ProfileResponse>);
  const client = {
    get: jest.fn((_url: string, _config?: unknown) => ok(stored)),
    patch: jest.fn((_url: string, body: Record<string, unknown>, _config?: unknown) => {
      stored = { ...stored, ...(body as Partial<ProfileResponse>) };
      return ok(stored);
    }),
  };
  return { client, current: () => stored };
}

function httpError(status: number, code?: string) {
  const config = { headers: {} } as InternalAxiosRequestConfig;
  const response = { status, data: code ? { detail: { code, message: code } } : {}, headers: {}, config, statusText: "" };
  return new AxiosError("Request failed", "ERR_BAD_REQUEST", config, {}, response as AxiosResponse);
}

const renderProfile = (service?: ProfileService, auth: AuthService = createMockAuthService(), store?: SessionStore) =>
  render(
    <AuthProvider service={auth} store={store}>
      <PrototypeProvider>
        <ProfileProvider service={service}>
          <ProfileScreen />
          <EditProfileScreen />
        </ProfileProvider>
      </PrototypeProvider>
    </AuthProvider>,
  );

test("Sign out ends the session on the server and on the device (FR-03)", async () => {
  const user = { id: 1, email: "demo@itu.edu.tr", displayName: "Demo Member", role: "USER" as const };
  const logout = jest.fn(async () => undefined);
  const auth: AuthService = {
    ...createMockAuthService(),
    refresh: async () => ({ accessToken: "a", refreshToken: "r2", expiresAt: Date.now() + 900_000, user }),
    logout,
  };
  const store = createMemorySessionStore({ refreshToken: "r1", user });
  await renderProfile(undefined, auth, store);
  await screen.findByText("Erinç Özarı");

  await fireEvent.press(screen.getByRole("button", { name: "Sign out" }));

  await waitFor(() => expect(logout).toHaveBeenCalledWith("r2"));
  expect(await store.load()).toBeNull();
});

test("demo mode: profile edits and selected activity preferences appear on the profile screen", async () => {
  await renderProfile();

  expect(await screen.findByText("Erinç Özarı")).toBeTruthy();
  expect(screen.getByText("Library · Cafeteria")).toBeTruthy();

  await fireEvent.changeText(screen.getByLabelText("Name"), "Ada Kaya");
  await fireEvent.changeText(screen.getByLabelText("Faculty or department"), "Mechanical Engineering");
  await fireEvent.changeText(screen.getByLabelText("Interests"), "Climbing, music");
  await fireEvent.press(screen.getByRole("button", { name: "Library" }));
  await fireEvent.press(screen.getByRole("button", { name: "Gym" }));

  expect(screen.getByRole("button", { name: "Library" }).props.accessibilityState.selected).toBe(false);
  expect(screen.getByRole("button", { name: "Gym" }).props.accessibilityState.selected).toBe(true);

  await fireEvent.press(screen.getByRole("button", { name: "Save changes" }));

  expect(await screen.findByText("Ada Kaya")).toBeTruthy();
  expect(screen.getByText("Mechanical Engineering · İTÜ member")).toBeTruthy();
  expect(screen.getByText("CLIMBING")).toBeTruthy();
  expect(screen.getByText("MUSIC")).toBeTruthy();
  expect(screen.getByText("Gym · Cafeteria")).toBeTruthy();
  expect(mockGoBack).toHaveBeenCalled();
});

describe("with the profile API (WBS-3.2b)", () => {
  test("loads the member's profile with their access token", async () => {
    const backend = fakeBackend();
    await renderProfile(createApiProfileService(() => TOKEN, backend.client));

    expect(await screen.findByText("Ece Yılmaz")).toBeTruthy();
    // No department yet, so the faculty is shown.
    expect(screen.getByText("Faculty of Architecture · İTÜ member")).toBeTruthy();
    expect(screen.getByText("SKETCHING")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Gym" }).props.accessibilityState.selected).toBe(true);
    expect(screen.getByRole("button", { name: "Library" }).props.accessibilityState.selected).toBe(false);
    expect(backend.client.get).toHaveBeenCalledWith("/users/me/profile", {
      headers: { Authorization: `Bearer ${TOKEN}` },
    });
  });

  test("saves only the changed fields and shows them again after the app reopens", async () => {
    const backend = fakeBackend();
    const service = createApiProfileService(() => TOKEN, backend.client);
    const first = await renderProfile(service);
    await screen.findByText("Ece Yılmaz");

    await fireEvent.changeText(screen.getByLabelText("Interests"), "Sketching, climbing, sketching");
    await fireEvent.press(screen.getByRole("button", { name: "Library" }));
    await fireEvent.press(screen.getByRole("button", { name: "Save changes" }));

    expect(backend.client.patch).toHaveBeenCalledWith(
      "/users/me/profile",
      { interests: ["Sketching", "climbing"], activity_preferences: { categories: ["Library", "Gym"] } },
      { headers: { Authorization: `Bearer ${TOKEN}` } },
    );
    expect(await screen.findByText("CLIMBING")).toBeTruthy();
    expect(screen.getByText("Library · Gym")).toBeTruthy();

    // Reopen the app: a fresh provider loads the saved profile from the server.
    await first.unmount();
    await renderProfile(createApiProfileService(() => TOKEN, backend.client));
    expect(await screen.findByText("CLIMBING")).toBeTruthy();
    expect(screen.getByText("Library · Gym")).toBeTruthy();
  });

  test("shows a loading state, then a retry when the profile can't be loaded", async () => {
    const backend = fakeBackend();
    let failLoad: (error: unknown) => void = () => undefined;
    backend.client.get.mockImplementationOnce(
      () => new Promise((_resolve, reject) => { failLoad = reject; }),
    );
    await renderProfile(createApiProfileService(() => TOKEN, backend.client));

    expect(screen.getAllByText("Loading your profile…").length).toBeGreaterThan(0);

    await act(async () => failLoad(new AxiosError("Network Error", "ERR_NETWORK")));
    expect(screen.getAllByText("Can’t reach CampusMatcher. Check your connection and try again.").length).toBeGreaterThan(0);

    await fireEvent.press(screen.getAllByRole("button", { name: "Try again" })[0]);
    expect(await screen.findByText("Ece Yılmaz")).toBeTruthy();
  });

  test("an empty name is caught before anything is sent", async () => {
    const backend = fakeBackend();
    await renderProfile(createApiProfileService(() => TOKEN, backend.client));
    await screen.findByText("Ece Yılmaz");

    await fireEvent.changeText(screen.getByLabelText("Name"), "   ");
    await fireEvent.press(screen.getByRole("button", { name: "Save changes" }));

    expect(screen.getByText("Add your name.")).toBeTruthy();
    expect(backend.client.patch).not.toHaveBeenCalled();
    expect(mockGoBack).not.toHaveBeenCalled();
  });

  test("an expired session keeps the form open with a message", async () => {
    const backend = fakeBackend();
    backend.client.patch.mockRejectedValueOnce(httpError(401));
    await renderProfile(createApiProfileService(() => TOKEN, backend.client));
    await screen.findByText("Ece Yılmaz");

    await fireEvent.changeText(screen.getByLabelText("Faculty or department"), "Interior Architecture");
    await fireEvent.press(screen.getByRole("button", { name: "Save changes" }));

    expect(await screen.findByText("Your session has ended. Sign in again.")).toBeTruthy();
    expect(screen.getByLabelText("Faculty or department").props.value).toBe("Interior Architecture");
    expect(mockGoBack).not.toHaveBeenCalled();
    expect(backend.current().department).toBeNull();
  });

  test("too many requests in a minute are explained instead of a generic error", async () => {
    const backend = fakeBackend();
    backend.client.patch.mockRejectedValueOnce(httpError(429, "RATE_LIMITED"));
    await renderProfile(createApiProfileService(() => TOKEN, backend.client));
    await screen.findByText("Ece Yılmaz");

    await fireEvent.changeText(screen.getByLabelText("Name"), "Ece");
    await fireEvent.press(screen.getByRole("button", { name: "Save changes" }));

    expect(await screen.findByText("Too many requests. Wait a moment and try again.")).toBeTruthy();
  });

  test("the server's DISPLAY_NAME_REQUIRED error is shown on the name field", async () => {
    const backend = fakeBackend();
    backend.client.patch.mockRejectedValueOnce(httpError(400, "DISPLAY_NAME_REQUIRED"));
    await renderProfile(createApiProfileService(() => TOKEN, backend.client));
    await screen.findByText("Ece Yılmaz");

    await fireEvent.changeText(screen.getByLabelText("Name"), "Ece");
    await fireEvent.press(screen.getByRole("button", { name: "Save changes" }));

    expect(await screen.findByText("Add your name.")).toBeTruthy();
  });

  test("saving with no changes goes back without a request", async () => {
    const backend = fakeBackend();
    await renderProfile(createApiProfileService(() => TOKEN, backend.client));
    await screen.findByText("Ece Yılmaz");

    await fireEvent.press(screen.getByRole("button", { name: "Save changes" }));

    expect(backend.client.patch).not.toHaveBeenCalled();
    expect(mockGoBack).toHaveBeenCalled();
  });

  test("the saved name reaches screens that still use sample data", async () => {
    const backend = fakeBackend();
    function PrototypeName() {
      const { profile } = usePrototypeData();
      return <Text>{`Prototype: ${profile.name} / ${profile.department}`}</Text>;
    }
    await render(
      <PrototypeProvider>
        <ProfileProvider service={createApiProfileService(() => TOKEN, backend.client)}>
          <PrototypeName />
        </ProfileProvider>
      </PrototypeProvider>,
    );

    expect(await screen.findByText("Prototype: Ece Yılmaz / Faculty of Architecture")).toBeTruthy();
  });
});

describe("profile helpers", () => {
  const saved: MyProfile = {
    name: "Ece",
    faculty: "",
    department: "Architecture",
    interests: ["Chess"],
    activityPreferences: ["Gym"],
  };

  test("parseInterests trims, drops empty items and repeats ignoring case", () => {
    expect(parseInterests(" chess ,  Board   games,, CHESS, ")).toEqual(["chess", "Board games"]);
  });

  test("toProfileUpdate uses the API field names and clears an empty department", () => {
    expect(toProfileUpdate({ name: " Ece ", department: " " })).toEqual({ display_name: "Ece", department: null });
    expect(toProfileUpdate({ activityPreferences: [] })).toEqual({ activity_preferences: { categories: [] } });
  });

  test("profileChanges keeps only what changed", () => {
    expect(
      profileChanges(saved, { name: "Ece ", department: "Architecture", interests: ["Chess"], activityPreferences: ["Gym"] }),
    ).toEqual({});
    expect(
      profileChanges(saved, { name: "Ece", department: "", interests: ["Chess"], activityPreferences: ["Gym", "Library"] }),
    ).toEqual({ department: "", activityPreferences: ["Library", "Gym"] });
  });

  test("validateProfileForm applies the API's limits", () => {
    expect(validateProfileForm({ name: "Ece", department: "", interests: [] })).toEqual({});
    expect(validateProfileForm({ name: "", department: "", interests: [] }).name).toBe("Add your name.");
    expect(validateProfileForm({ name: "Ece", department: "", interests: Array.from({ length: 11 }, (_, i) => `i${i}`) }).interests)
      .toBe("Add up to 10 interests.");
    expect(validateProfileForm({ name: "Ece", department: "", interests: ["x".repeat(31)] }).interests)
      .toBe("Keep each interest under 30 characters.");
  });

  test("the API is only used with a real access token", () => {
    expect(usesProfileApi(undefined)).toBe(false);
    expect(usesProfileApi("mock-token-1-1700000000")).toBe(false);
    expect(usesProfileApi(TOKEN)).toBe(true);
  });

  test("a missing token fails as an expired session without calling the API", async () => {
    const backend = fakeBackend();
    await expect(createApiProfileService(() => undefined, backend.client).getMyProfile()).rejects.toMatchObject({
      code: "SESSION_EXPIRED",
    });
    expect(backend.client.get).not.toHaveBeenCalled();
  });
});
