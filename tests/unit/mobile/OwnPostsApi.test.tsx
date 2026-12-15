import { fireEvent, render, screen, waitFor } from "@testing-library/react-native";
import type { ReactElement } from "react";
import {
  ActivityApiError,
  type ActivityService,
  type OwnActivityBody,
} from "../../../mobile/src/activities/activityService";
import { AuthProvider } from "../../../mobile/src/auth/AuthContext";
import { createMemorySessionStore } from "../../../mobile/src/auth/sessionStore";
import type { AuthService, AuthUser } from "../../../mobile/src/auth/types";
import { PrototypeProvider } from "../../../mobile/src/prototype/PrototypeData";
import CreateActivityScreen from "../../../mobile/src/screens/CreateActivityScreen";
import HomeScreen from "../../../mobile/src/screens/HomeScreen";

// WBS-4.3b: Add Activity and the member's own posts, connected to the post API.

const mockNavigate = jest.fn();
let mockRouteParams: { activityId?: string } | undefined;

jest.mock("@react-navigation/native", () => ({
  useNavigation: () => ({ navigate: mockNavigate, goBack: jest.fn() }),
  useRoute: () => ({ params: mockRouteParams }),
  useFocusEffect: (effect: () => void | (() => void)) => {
    const { useEffect } = jest.requireActual("react");
    useEffect(effect, [effect]);
  },
}));

// Thursday, 10 December 2026, 15:00 local time.
const now = () => new Date(2026, 11, 10, 15, 0);

const user: AuthUser = { id: 42, email: "enes@itu.edu.tr", displayName: "Enes Durukan", role: "USER" };

function fakeAuth(): AuthService {
  return {
    register: jest.fn(),
    verifyEmail: jest.fn(),
    resendCode: jest.fn(),
    login: jest.fn(),
    refresh: jest.fn(async () => ({
      accessToken: "access",
      refreshToken: "refresh-2",
      expiresAt: Date.now() + 15 * 60 * 1000,
      user,
    })),
    logout: jest.fn(async () => undefined),
  };
}

function ownPost(overrides: Partial<OwnActivityBody> = {}): OwnActivityBody {
  return {
    id: 7,
    category: "Library",
    venue: { id: 1, name: "Mustafa İnan Merkez Kütüphanesi" },
    planned_date: "2026-12-10",
    start_time: "19:00:00",
    end_time: "23:00:00",
    note: "Exam week",
    status: "OPEN",
    ...overrides,
  };
}

const venues = {
  Library: [
    { id: 1, name: "Mustafa İnan Merkez Kütüphanesi" },
    { id: 2, name: "Rektörlük Kütüphanesi" },
  ],
  Gym: [{ id: 15, name: "Merkez Spor Salonu" }],
  Cafeteria: [{ id: 21, name: "İTÜ Yemekhane" }],
};

function fakeActivities(overrides: Partial<ActivityService> = {}): jest.Mocked<ActivityService> {
  return {
    getVenues: jest.fn(async (category) => venues[category]),
    listMine: jest.fn(async () => [ownPost()]),
    get: jest.fn(async () => ownPost()),
    create: jest.fn(async () => ownPost()),
    update: jest.fn(async () => ownPost()),
    remove: jest.fn(async () => undefined),
    ...overrides,
  } as jest.Mocked<ActivityService>;
}

async function renderSignedIn(ui: ReactElement) {
  await render(
    <AuthProvider service={fakeAuth()} store={createMemorySessionStore({ refreshToken: "refresh-1", user })} mode="api">
      <PrototypeProvider>{ui}</PrototypeProvider>
    </AuthProvider>,
  );
}

beforeEach(() => {
  mockNavigate.mockClear();
  mockRouteParams = undefined;
});

describe("Home with the API", () => {
  test("lists the member's own open and matched posts, not the sample ones", async () => {
    const service = fakeActivities({
      listMine: jest.fn(async () => [
        ownPost(),
        ownPost({ id: 8, category: "Gym", venue: { id: 15, name: "Merkez Spor Salonu" }, planned_date: "2026-12-11", status: "MATCHED" }),
        ownPost({ id: 9, status: "CLOSED" }),
      ]),
    });
    await renderSignedIn(<HomeScreen now={now} activityService={service} />);

    expect(await screen.findByLabelText("Library at Mustafa İnan Merkez Kütüphanesi, Today 19:00–23:00")).toBeTruthy();
    expect(screen.getByLabelText("Gym at Merkez Spor Salonu, Tomorrow 19:00–23:00")).toBeTruthy();
    expect(screen.getAllByRole("button", { name: /^Library at|^Gym at|^Cafeteria at/ })).toHaveLength(2);
    expect(screen.queryByText(/Prototype preview/)).toBeNull();
  });

  test("the posts are read once when Home is shown", async () => {
    const service = fakeActivities();
    await renderSignedIn(<HomeScreen now={now} activityService={service} />);

    await screen.findByLabelText("Library at Mustafa İnan Merkez Kütüphanesi, Today 19:00–23:00");
    expect(service.listMine).toHaveBeenCalledTimes(1);
  });

  test("an own post opens in the edit form", async () => {
    await renderSignedIn(<HomeScreen now={now} activityService={fakeActivities()} />);

    await fireEvent.press(await screen.findByLabelText("Library at Mustafa İnan Merkez Kütüphanesi, Today 19:00–23:00"));

    expect(mockNavigate).toHaveBeenCalledWith("CreateActivity", { activityId: "7" });
  });

  test("a list that can't be loaded can be loaded again", async () => {
    const listMine = jest
      .fn()
      .mockRejectedValueOnce(new ActivityApiError("NETWORK", "Can’t reach CampusMatcher. Check your connection and try again."))
      .mockResolvedValueOnce([ownPost()]);
    await renderSignedIn(<HomeScreen now={now} activityService={fakeActivities({ listMine })} />);

    expect(await screen.findByText("Can’t reach CampusMatcher. Check your connection and try again.")).toBeTruthy();
    await fireEvent.press(screen.getByRole("button", { name: "Try again" }));

    expect(await screen.findByLabelText("Library at Mustafa İnan Merkez Kütüphanesi, Today 19:00–23:00")).toBeTruthy();
  });

  test("with no posts, Home invites the member to add one", async () => {
    await renderSignedIn(<HomeScreen now={now} activityService={fakeActivities({ listMine: jest.fn(async () => []) })} />);

    expect(await screen.findByText("Your calendar is open.")).toBeTruthy();
  });
});

describe("Add Activity with the API", () => {
  async function fillWindow(start: string, end: string) {
    await fireEvent.changeText(screen.getByLabelText("Start time"), start);
    await fireEvent.changeText(screen.getByLabelText("End time"), end);
  }

  test("the venues come from the İTÜ venue list of the chosen category", async () => {
    const service = fakeActivities();
    await renderSignedIn(<CreateActivityScreen now={now} activityService={service} />);

    expect(await screen.findByRole("button", { name: "Mustafa İnan Merkez Kütüphanesi" })).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Central Library" })).toBeNull();

    await fireEvent.press(screen.getByRole("button", { name: "Gym" }));

    expect(await screen.findByRole("button", { name: "Merkez Spor Salonu" })).toBeTruthy();
    expect(service.getVenues).toHaveBeenCalledWith("Gym");
  });

  test("a published post is sent to the API and the member goes back to Home", async () => {
    const service = fakeActivities();
    await renderSignedIn(<CreateActivityScreen now={now} activityService={service} />);

    await fireEvent.press(await screen.findByRole("button", { name: "Rektörlük Kütüphanesi" }));
    await fireEvent.press(screen.getByRole("button", { name: "Tomorrow" }));
    await fillWindow("9:30", "11:00");
    await fireEvent.changeText(screen.getByLabelText("A note for your campus buddy"), "Thesis writing");
    await fireEvent.press(screen.getByRole("button", { name: "Publish activity" }));

    await waitFor(() => expect(mockNavigate).toHaveBeenCalledWith("Home", undefined, { pop: true }));
    expect(service.create).toHaveBeenCalledWith({
      category: "Library",
      venueId: 2,
      date: "2026-12-11",
      start: "09:30",
      end: "11:00",
      note: "Thesis writing",
    });
  });

  test("the form still checks the time window before sending", async () => {
    const service = fakeActivities();
    await renderSignedIn(<CreateActivityScreen now={now} activityService={service} />);

    await fireEvent.press(await screen.findByRole("button", { name: "Rektörlük Kütüphanesi" }));
    await fillWindow("22:00", "01:00");
    await fireEvent.press(screen.getByRole("button", { name: "Publish activity" }));

    expect(screen.getByText("The activity must end by 23:59 of the planned day.")).toBeTruthy();
    expect(service.create).not.toHaveBeenCalled();
  });

  test("a time problem found by the server is shown at the time field", async () => {
    const service = fakeActivities({
      create: jest.fn(async () => {
        throw new ActivityApiError("START_IN_PAST", "The start time has already passed. Choose a time from now on.", "start");
      }),
    });
    await renderSignedIn(<CreateActivityScreen now={now} activityService={service} />);

    await fireEvent.press(await screen.findByRole("button", { name: "Rektörlük Kütüphanesi" }));
    await fillWindow("15:00", "16:00");
    await fireEvent.press(screen.getByRole("button", { name: "Publish activity" }));

    expect(await screen.findByText("The start time has already passed. Choose a time from now on.")).toBeTruthy();
    expect(mockNavigate).not.toHaveBeenCalled();
  });

  test("an overlapping post is refused with a message for the whole form", async () => {
    const service = fakeActivities({
      create: jest.fn(async () => {
        throw new ActivityApiError("OVERLAPPING_POST", "You already have an open plan in this time window.");
      }),
    });
    await renderSignedIn(<CreateActivityScreen now={now} activityService={service} />);

    await fireEvent.press(await screen.findByRole("button", { name: "Rektörlük Kütüphanesi" }));
    await fillWindow("19:00", "20:00");
    await fireEvent.press(screen.getByRole("button", { name: "Publish activity" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("You already have an open plan in this time window.");
    expect(mockNavigate).not.toHaveBeenCalled();
  });

  test("venues that can't be loaded can be loaded again", async () => {
    const getVenues = jest
      .fn()
      .mockRejectedValueOnce(new ActivityApiError("NETWORK", "Can’t reach CampusMatcher. Check your connection and try again."))
      .mockImplementation(async (category: keyof typeof venues) => venues[category]);
    await renderSignedIn(<CreateActivityScreen now={now} activityService={fakeActivities({ getVenues })} />);

    expect(await screen.findByText("Can’t reach CampusMatcher. Check your connection and try again.")).toBeTruthy();
    await fireEvent.press(screen.getByRole("button", { name: "Try again" }));

    expect(await screen.findByRole("button", { name: "Mustafa İnan Merkez Kütüphanesi" })).toBeTruthy();
  });
});

describe("Editing an own post", () => {
  beforeEach(() => {
    mockRouteParams = { activityId: "7" };
  });

  test("opens with the post's details", async () => {
    await renderSignedIn(<CreateActivityScreen now={now} activityService={fakeActivities()} />);

    expect(await screen.findByText("Change your plan")).toBeTruthy();
    expect(screen.getByLabelText("Start time").props.value).toBe("19:00");
    expect(screen.getByLabelText("End time").props.value).toBe("23:00");
    expect(screen.getByLabelText("A note for your campus buddy").props.value).toBe("Exam week");
    expect(screen.getByText("Library · Mustafa İnan Merkez Kütüphanesi")).toBeTruthy();
  });

  test("a note can be changed while the activity is under way; only the note is sent", async () => {
    const service = fakeActivities();
    const evening = () => new Date(2026, 11, 10, 20, 0);
    await renderSignedIn(<CreateActivityScreen now={evening} activityService={service} />);

    await fireEvent.changeText(await screen.findByLabelText("A note for your campus buddy"), "Room 3, second floor");
    await fireEvent.press(screen.getByRole("button", { name: "Save changes" }));

    await waitFor(() => expect(mockNavigate).toHaveBeenCalledWith("Home", undefined, { pop: true }));
    expect(service.update).toHaveBeenCalledWith(7, { note: "Room 3, second floor" });
  });

  test("a new time window and venue are sent together", async () => {
    const service = fakeActivities();
    await renderSignedIn(<CreateActivityScreen now={now} activityService={service} />);

    await fireEvent.press(await screen.findByRole("button", { name: "Rektörlük Kütüphanesi" }));
    await fireEvent.changeText(screen.getByLabelText("End time"), "22:00");
    await fireEvent.press(screen.getByRole("button", { name: "Save changes" }));

    await waitFor(() => expect(mockNavigate).toHaveBeenCalledWith("Home", undefined, { pop: true }));
    expect(service.update).toHaveBeenCalledWith(7, {
      venueId: 2,
      date: "2026-12-10",
      start: "19:00",
      end: "22:00",
    });
  });

  test("a post is deleted only after the member confirms", async () => {
    const service = fakeActivities();
    await renderSignedIn(<CreateActivityScreen now={now} activityService={service} />);

    await fireEvent.press(await screen.findByRole("button", { name: "Delete this plan" }));
    expect(service.remove).not.toHaveBeenCalled();
    await fireEvent.press(screen.getByRole("button", { name: "Keep it" }));
    expect(screen.queryByRole("button", { name: "Yes, delete it" })).toBeNull();

    await fireEvent.press(screen.getByRole("button", { name: "Delete this plan" }));
    expect(screen.getByText("Its pending join requests and their chats are deleted too.")).toBeTruthy();
    await fireEvent.press(screen.getByRole("button", { name: "Yes, delete it" }));

    await waitFor(() => expect(mockNavigate).toHaveBeenCalledWith("Home", undefined, { pop: true }));
    expect(service.remove).toHaveBeenCalledWith(7);
  });

  test("a matched post can't be changed", async () => {
    const service = fakeActivities({ get: jest.fn(async () => ownPost({ status: "MATCHED" })) });
    await renderSignedIn(<CreateActivityScreen now={now} activityService={service} />);

    expect(await screen.findByText("This plan is matched")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Save changes" })).toBeNull();
    await fireEvent.press(screen.getByRole("button", { name: "See requests for your plans" }));
    expect(mockNavigate).toHaveBeenCalledWith("Requests", { tab: "Incoming" });
  });

  test("FR-28: a matched post can be deleted after a confirmation that the match is cancelled", async () => {
    const service = fakeActivities({ get: jest.fn(async () => ownPost({ status: "MATCHED" })) });
    await renderSignedIn(<CreateActivityScreen now={now} activityService={service} />);

    await fireEvent.press(await screen.findByRole("button", { name: "Delete this plan" }));
    expect(screen.getByText(/The match is cancelled and your companion is told/)).toBeTruthy();
    await fireEvent.press(screen.getByRole("button", { name: "Keep it" }));
    expect(service.remove).not.toHaveBeenCalled();

    await fireEvent.press(screen.getByRole("button", { name: "Delete this plan" }));
    await fireEvent.press(screen.getByRole("button", { name: "Yes, delete it" }));
    expect(service.remove).toHaveBeenCalledWith(7);
    await waitFor(() => expect(mockNavigate).toHaveBeenCalledWith("Home", undefined, { pop: true }));
  });

  test("a failed deletion of a matched post shows the reason and stays", async () => {
    const service = fakeActivities({
      get: jest.fn(async () => ownPost({ status: "MATCHED" })),
      remove: jest.fn(async () => {
        throw new ActivityApiError("NETWORK", "Can’t reach CampusMatcher. Check your connection and try again.");
      }),
    });
    await renderSignedIn(<CreateActivityScreen now={now} activityService={service} />);

    await fireEvent.press(await screen.findByRole("button", { name: "Delete this plan" }));
    await fireEvent.press(screen.getByRole("button", { name: "Yes, delete it" }));

    expect(await screen.findByText("Can’t reach CampusMatcher. Check your connection and try again.")).toBeTruthy();
    expect(mockNavigate).not.toHaveBeenCalledWith("Home", undefined, { pop: true });
  });

  test("a post that no longer exists says so", async () => {
    const service = fakeActivities({
      get: jest.fn(async () => {
        throw new ActivityApiError("POST_NOT_FOUND", "This plan has ended or was removed.");
      }),
    });
    await renderSignedIn(<CreateActivityScreen now={now} activityService={service} />);

    expect(await screen.findByText("This plan has ended or was removed.")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Save changes" })).toBeNull();
  });
});
