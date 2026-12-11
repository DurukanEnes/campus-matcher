import { act, fireEvent, render, screen } from "@testing-library/react-native";
import { AxiosError, type AxiosResponse, type InternalAxiosRequestConfig } from "axios";
import { AuthProvider } from "../../../mobile/src/auth/AuthContext";
import { createMockAuthService } from "../../../mobile/src/auth/mockAuthService";
import { JoinActivityProvider } from "../../../mobile/src/joinActivity/JoinActivityContext";
import { createJoinActivityService, joinActivityError, type JoinActivityService } from "../../../mobile/src/joinActivity/joinActivityService";
import { ProfileProvider, useProfile } from "../../../mobile/src/profile/ProfileContext";
import { DEMO_PROFILE, ProfileError, createMockProfileService, toProfileUpdate, type ProfileService } from "../../../mobile/src/profile/profileService";
import { PrototypeProvider, type Activity } from "../../../mobile/src/prototype/PrototypeData";
import ActivityDetailScreen from "../../../mobile/src/screens/ActivityDetailScreen";
import ActivityFeedScreen, { filterFeed } from "../../../mobile/src/screens/ActivityFeedScreen";
import { EditProfileScreen, ProfileScreen } from "../../../mobile/src/screens/ProfileScreens";
import RequestsScreen from "../../../mobile/src/screens/RequestsScreen";

let mockParams: Record<string, string> | undefined;

jest.mock("@react-navigation/native", () => ({
  useNavigation: () => ({ navigate: jest.fn(), goBack: jest.fn() }),
  useRoute: () => ({ params: mockParams }),
}));

beforeEach(() => {
  mockParams = undefined;
});

describe("the profile belongs to the signed-in member", () => {
  const tree = (service: ProfileService, extra?: React.ReactNode) => (
    <AuthProvider service={createMockAuthService()}>
      <PrototypeProvider>
        <ProfileProvider service={service}>
          <ProfileScreen />
          <EditProfileScreen />
          {extra}
        </ProfileProvider>
      </PrototypeProvider>
    </AuthProvider>
  );
  const deferred = () => {
    let resolve!: (profile: typeof DEMO_PROFILE) => void;
    const promise = new Promise<typeof DEMO_PROFILE>((done) => (resolve = done));
    return { promise, resolve };
  };

  test("the previous member's profile is gone while the new one loads", async () => {
    const view = await render(tree(createMockProfileService()));
    await screen.findByText("Erinç Özarı");
    const next = deferred();
    await view.rerender(tree({ ...createMockProfileService(), getMyProfile: () => next.promise }));

    expect(screen.queryByText("Erinç Özarı")).toBeNull();
    expect(screen.queryByLabelText("Name")).toBeNull();
    expect(screen.getAllByText("Loading your profile…").length).toBeGreaterThan(0);

    next.resolve({ ...DEMO_PROFILE, name: "Ada Demir" });
    expect(await screen.findByText("Ada Demir")).toBeTruthy();
    expect(screen.getByLabelText("Name").props.value).toBe("Ada Demir");
  });

  test("a failed load shows the error, not the previous member", async () => {
    const view = await render(tree(createMockProfileService()));
    await screen.findByText("Erinç Özarı");
    const failing = createMockProfileService();
    await view.rerender(tree({ ...failing, getMyProfile: () => Promise.reject(new ProfileError("NETWORK", "You are offline.")) }));

    expect((await screen.findAllByText("You are offline.")).length).toBeGreaterThan(0);
    expect(screen.queryByText("Erinç Özarı")).toBeNull();
  });

  test("a save that ends after the account changed doesn't come back", async () => {
    const saved = deferred();
    let save!: ReturnType<typeof useProfile>["save"];
    function Capture() {
      save = useProfile().save;
      return null;
    }
    const view = await render(tree({ ...createMockProfileService(), updateMyProfile: () => saved.promise }, <Capture />));
    await screen.findByText("Erinç Özarı");
    const saving = save({ name: "Old Member" });
    await view.rerender(tree(createMockProfileService({ ...DEMO_PROFILE, name: "Ada Demir" }), <Capture />));
    await screen.findByText("Ada Demir");

    await act(async () => {
      saved.resolve({ ...DEMO_PROFILE, name: "Old Member" });
      await saving;
    });

    expect(await screen.findByText("Ada Demir")).toBeTruthy();
    expect(screen.queryByText("Old Member")).toBeNull();
  });
});

test("FR-20: a refused request doesn't reveal that the host blocked the member", async () => {
  const config = { headers: {} } as InternalAxiosRequestConfig;
  const refused = new AxiosError("Forbidden", "ERR_BAD_REQUEST", config, {}, {
    status: 403, data: { detail: { code: "JOIN_REQUEST_NOT_ALLOWED" } }, headers: {}, config, statusText: "",
  } as AxiosResponse);
  const item = {
    id: 11, owner_id: 2, owner_name: "Ada Demir", category: "Gym", venue: "Ayazağa Campus Gym",
    planned_date: "2026-12-12", start_time: "18:30:00", end_time: "19:30:00", note: null,
  };
  const client = {
    get: jest.fn(async (url: string) => ({ data: url === "/activities" ? { items: [item], next_cursor: null, has_more: false } : [] })),
    post: jest.fn().mockRejectedValue(refused),
  };
  mockParams = { activityId: "11" };
  await render(
    <PrototypeProvider>
      <JoinActivityProvider service={createJoinActivityService(client as never)} me={{ id: 1, name: "Ece", department: "" }}>
        <ActivityFeedScreen />
        <ActivityDetailScreen />
      </JoinActivityProvider>
    </PrototypeProvider>,
  );

  await fireEvent.press(await screen.findByRole("button", { name: /Send join request/ }));

  expect(await screen.findByText("Plan not found")).toBeTruthy();
  expect(screen.queryByText(/block/i)).toBeNull();
});

test.each([
  ["inan", "Mustafa İnan Merkez Kütüphanesi"],
  ["İNAN", "Mustafa İnan Merkez Kütüphanesi"],
  ["kutuphane", "Mustafa İnan Merkez Kütüphanesi"],
  ["itü", "İTÜ Yemekhane"],
  ["insaat", "İnşaat Fakültesi"],
  ["isik", "Işık Salonu"],
])("searching %s finds %s", (venue, name) => {
  const post = { status: "open", hostId: "2", category: "Library", venue: name, time: "10:00–11:00" } as Activity;
  expect(filterFeed([post], { category: "All", hour: "Any time", venue })).toHaveLength(1);
  expect(filterFeed([post], { category: "All", hour: "Any time", venue: "xyz" })).toHaveLength(0);
});

test("a notification switches the open Requests screen to its tab", async () => {
  const tree = () => <PrototypeProvider><RequestsScreen /></PrototypeProvider>;
  const isSelected = (name: string) => screen.getByRole("button", { name }).props.accessibilityState.selected;
  mockParams = { tab: "Incoming" };
  const view = await render(tree());
  expect(isSelected("Incoming")).toBe(true);

  mockParams = { tab: "Sent" };
  await view.rerender(tree());
  expect(isSelected("Sent")).toBe(true);

  // The member can still change the tab, and the same notification works a second time.
  await fireEvent.press(screen.getByRole("button", { name: "Incoming" }));
  expect(isSelected("Incoming")).toBe(true);
  mockParams = { tab: "Sent" };
  await view.rerender(tree());
  expect(isSelected("Sent")).toBe(true);
});

describe("a faculty without a department", () => {
  const facultyOnly = { ...DEMO_PROFILE, faculty: "Faculty of Mines", department: "" };
  const openForm = async () => {
    const service = createMockProfileService(facultyOnly);
    const update = jest.spyOn(service, "updateMyProfile");
    await render(
      <AuthProvider service={createMockAuthService()}>
        <PrototypeProvider>
          <ProfileProvider service={service}><EditProfileScreen /></ProfileProvider>
        </PrototypeProvider>
      </AuthProvider>,
    );
    return { update, field: await screen.findByLabelText("Faculty or department") };
  };

  test("is filled in on the edit form and not sent when it wasn't changed", async () => {
    const { update, field } = await openForm();
    expect(field.props.value).toBe("Faculty of Mines");

    await fireEvent.changeText(screen.getByLabelText("Name"), "Ada Demir");
    await fireEvent.press(screen.getByRole("button", { name: "Save changes" }));
    expect(update).toHaveBeenCalledWith({ name: "Ada Demir" });
  });

  test("can be cleared", async () => {
    const { update, field } = await openForm();
    await fireEvent.changeText(field, "");
    await fireEvent.press(screen.getByRole("button", { name: "Save changes" }));
    expect(update).toHaveBeenCalledWith({ department: "", faculty: "" });
    expect(toProfileUpdate({ department: "", faculty: "" })).toEqual({ department: null, faculty: null });
  });
});

describe("the request inbox when one post fails", () => {
  const post = (id: number) => ({
    id, category: "Gym", venue: "Ayazağa Campus Gym", planned_date: "2026-12-12",
    start_time: "18:30:00", end_time: "19:30:00", note: null, status: "OPEN",
  });
  const request = {
    id: 5, activity_id: 12, requester_id: 2, message: "Can I join?", status: "PENDING", created_at: "2026-12-11T08:00:00Z",
    requester_profile: { full_name: "Ada Demir", faculty: null, department: null },
  };
  const openInbox = async (failure: unknown) => {
    const service: JoinActivityService = {
      ...createJoinActivityService({} as never),
      getMyActivities: jest.fn(async () => [post(11), post(12)] as never),
      getIncomingRequests: jest.fn(async (id: number) => {
        if (id === 11) throw failure;
        return [request] as never;
      }),
      getSentRequests: jest.fn(async () => []),
    };
    mockParams = { tab: "Incoming" };
    await render(
      <PrototypeProvider>
        <JoinActivityProvider service={service} me={{ id: 1, name: "Ece", department: "" }}><RequestsScreen /></JoinActivityProvider>
      </PrototypeProvider>,
    );
  };

  test("a removed post doesn't hide the other requests", async () => {
    await openInbox(joinActivityError("not-found"));
    expect(await screen.findByText(/Ada Demir/)).toBeTruthy();
  });

  test("a lost connection is still reported", async () => {
    await openInbox(joinActivityError("NETWORK"));
    expect(await screen.findByText(/Can’t reach CampusMatcher/)).toBeTruthy();
  });
});
