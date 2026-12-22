import { act, fireEvent, render, screen } from "@testing-library/react-native";
import { Alert, type AlertButton } from "react-native";
import { AxiosError, type AxiosResponse, type InternalAxiosRequestConfig } from "axios";
import { JoinActivityProvider } from "../../../mobile/src/joinActivity/JoinActivityContext";
import {
  createJoinActivityService,
  dateLabel,
  fromFeedItem,
  joinActivityError,
  timeLabel,
  toJoinActivityError,
  type FeedItemBody,
  type IncomingJoinRequestBody,
  type JoinActivityService,
  type JoinRequestBody,
  type OwnActivityBody,
} from "../../../mobile/src/joinActivity/joinActivityService";
import { PrototypeProvider } from "../../../mobile/src/prototype/PrototypeData";
import ActivityDetailScreen from "../../../mobile/src/screens/ActivityDetailScreen";
import ActivityFeedScreen from "../../../mobile/src/screens/ActivityFeedScreen";
import RequestsScreen from "../../../mobile/src/screens/RequestsScreen";

const mockNavigate = jest.fn();
let mockParams: Record<string, string> | undefined;

jest.mock("@react-navigation/native", () => ({
  useNavigation: () => ({ navigate: mockNavigate, goBack: jest.fn() }),
  useRoute: () => ({ params: mockParams }),
  useFocusEffect: (effect: () => void | (() => void)) => {
    const { useEffect } = jest.requireActual("react");
    useEffect(effect, [effect]);
  },
}));

const alertSpy = jest.spyOn(Alert, "alert");

beforeEach(() => {
  mockNavigate.mockClear();
  alertSpy.mockClear();
  mockParams = undefined;
});

/** Presses a button of the last native Alert, as the user would on the device. */
async function pressAlertButton(text: string) {
  const buttons = (alertSpy.mock.calls.at(-1)?.[2] ?? []) as AlertButton[];
  const button = buttons.find((item) => item.text === text);
  if (!button) throw new Error(`No alert button "${text}"`);
  await act(async () => button.onPress?.());
}

const TODAY = new Date(2026, 11, 8, 10, 0);
const today = () => TODAY;

const ECE = { id: 1, name: "Ece Yılmaz", department: "Architecture" };
const ADA = { id: 2, name: "Ada Demir", department: "Computer Engineering" };
const MERT = { id: 3, name: "Mert Kaya", department: "Physics" };
const people = [ECE, ADA, MERT];

type Post = FeedItemBody & { status: OwnActivityBody["status"] };

/** An in-memory stand-in for the feed, post, profile, and join request APIs, shared by every member. */
function fakeBackend() {
  const posts: Post[] = [
    { id: 11, owner_id: ADA.id, category: "Gym", venue: "Ayazağa Campus Gym", planned_date: "2026-12-08", start_time: "18:30:00", end_time: "19:30:00", note: "Leg day, all levels welcome.", status: "OPEN" },
    { id: 12, owner_id: MERT.id, category: "Library", venue: "Mustafa İnan Library", planned_date: "2026-12-09", start_time: "10:00:00", end_time: "12:00:00", note: "Quiet study session.", status: "OPEN" },
    { id: 13, owner_id: ECE.id, category: "Cafeteria", venue: "Central Cafeteria", planned_date: "2026-12-08", start_time: "12:30:00", end_time: "13:30:00", note: "Lunch?", status: "OPEN" },
  ];
  const requests: JoinRequestBody[] = [];
  let nextRequestId = 100;

  const serviceFor = (viewerId: number): jest.Mocked<JoinActivityService> => ({
    getFeed: jest.fn(async (query) => {
      const items = posts
        .filter((post) => post.status === "OPEN" && post.owner_id !== viewerId)
        .filter((post) => !query.category || post.category === query.category)
        .filter((post) => {
          const hour = Number(post.start_time.slice(0, 2));
          return (query.from === undefined || hour >= query.from) && (query.to === undefined || hour < query.to);
        })
        .map(({ status: _status, ...item }) => item);
      return { items, nextCursor: null, hasMore: false };
    }),
    getMember: jest.fn(async (id) => {
      const person = people.find((item) => item.id === id);
      if (!person) throw joinActivityError("not-found");
      return { name: person.name, department: person.department };
    }),
    getBlockedMemberIds: jest.fn(async () => []),
    getMyActivities: jest.fn(async () =>
      posts
        .filter((post) => post.owner_id === viewerId)
        .map((post) => ({ ...post, venue: { id: post.id, name: post.venue } })),
    ),
    getIncomingRequests: jest.fn(async (activityId): Promise<IncomingJoinRequestBody[]> =>
      requests
        .filter((request) => request.activity_id === activityId)
        .map((request) => {
          const person = people.find((item) => item.id === request.requester_id)!;
          const { status: _status, note: _note, ...post } = posts.find((item) => item.id === activityId)!;
          return {
            ...request,
            activity: { ...post, owner_name: people.find((item) => item.id === post.owner_id)!.name },
            requester_profile: { full_name: person.name, faculty: null, department: person.department },
          };
        }),
    ),
    getSentRequests: jest.fn(async () =>
      requests
        .filter((request) => request.requester_id === viewerId)
        .map((request) => {
          const { status: _status, note: _note, ...post } = posts.find((item) => item.id === request.activity_id)!;
          const owner = people.find((person) => person.id === post.owner_id)!;
          return { ...request, activity: { ...post, owner_name: owner.name } };
        }),
    ),
    sendJoinRequest: jest.fn(async (activityId, message) => {
      const post = posts.find((item) => item.id === activityId);
      if (!post) throw joinActivityError("not-found");
      if (post.owner_id === viewerId) throw joinActivityError("own-post");
      if (post.status !== "OPEN") throw joinActivityError("closed");
      if (requests.some((item) => item.activity_id === activityId && item.requester_id === viewerId && item.status === "PENDING")) {
        throw joinActivityError("duplicate");
      }
      const request: JoinRequestBody = {
        id: nextRequestId++,
        activity_id: activityId,
        requester_id: viewerId,
        request_message: message.trim(),
        status: "PENDING",
        created_at: "2026-12-08T10:00:00Z",
        responded_at: null,
        // The backend opens the request's chat with the request message (WBS-6.1).
        chat_id: 700 + nextRequestId - 1,
      };
      requests.unshift(request);
      return request;
    }),
    withdrawRequest: jest.fn(async (requestId) => {
      const index = requests.findIndex((item) => item.id === requestId && item.requester_id === viewerId);
      if (index < 0) throw joinActivityError("not-found");
      if (requests[index].status !== "PENDING") throw joinActivityError("REQUEST_NOT_PENDING");
      requests.splice(index, 1);
    }),
    cancelMatch: jest.fn(async (matchId) => {
      const request = requests.find((item) => item.match_id === matchId);
      if (!request || request.status !== "ACCEPTED") throw joinActivityError("MATCH_NOT_ACTIVE");
      request.status = "CANCELLED";
      request.match_id = null;
      posts.find((post) => post.id === request.activity_id)!.status = "OPEN";
    }),
    acceptRequest: jest.fn(async (requestId) => {
      const request = requests.find((item) => item.id === requestId)!;
      for (const other of requests) {
        if (other.activity_id === request.activity_id && other.status === "PENDING") {
          other.status = other.id === requestId ? "ACCEPTED" : "REJECTED";
        }
      }
      request.match_id = 500 + requestId;
      posts.find((post) => post.id === request.activity_id)!.status = "MATCHED";
    }),
    rejectRequest: jest.fn(async (requestId) => {
      requests.find((item) => item.id === requestId)!.status = "REJECTED";
    }),
  });

  return { posts, requests, serviceFor };
}

const renderTree = (me: typeof ECE, service: JoinActivityService, screens: React.ReactNode) => (
  <PrototypeProvider>
    <JoinActivityProvider service={service} me={me} today={today}>
      {screens}
    </JoinActivityProvider>
  </PrototypeProvider>
);

const renderAs = (me: typeof ECE, service: JoinActivityService, screens: React.ReactNode) =>
  render(renderTree(me, service, screens));

const plans = (count: number) => `${count} ${count === 1 ? "plan" : "plans"}`;

describe("feed (FR-10 to FR-12)", () => {
  test("shows other members' open posts with their hosts' names", async () => {
    const backend = fakeBackend();
    await renderAs(ECE, backend.serviceFor(ECE.id), <ActivityFeedScreen />);

    expect(await screen.findByText(plans(2))).toBeTruthy();
    expect(screen.getByText("Ada Demir")).toBeTruthy();
    expect(screen.getByText("Mert Kaya")).toBeTruthy();
    expect(screen.getByLabelText("Gym at Ayazağa Campus Gym, Today 18:30–19:30")).toBeTruthy();
    expect(screen.getByLabelText("Library at Mustafa İnan Library, Tomorrow 10:00–12:00")).toBeTruthy();
    // Ece's own post is not in her feed.
    expect(screen.queryByText("Central Cafeteria")).toBeNull();
  });

  test("category and hour filters are sent to the API", async () => {
    const backend = fakeBackend();
    const service = backend.serviceFor(ECE.id);
    await renderAs(ECE, service, <ActivityFeedScreen />);
    await screen.findByText(plans(2));

    await fireEvent.press(screen.getByRole("button", { name: "Gym" }));
    expect(service.getFeed).toHaveBeenLastCalledWith({ category: "Gym" });
    expect(await screen.findByText(plans(1))).toBeTruthy();

    await fireEvent.press(screen.getByRole("button", { name: "Before 12:00" }));
    expect(service.getFeed).toHaveBeenLastCalledWith({ category: "Gym", from: 0, to: 12 });
    expect(await screen.findByText("No plans match just yet.")).toBeTruthy();

    await fireEvent.press(screen.getByRole("button", { name: "All" }));
    expect(service.getFeed).toHaveBeenLastCalledWith({ from: 0, to: 12 });
    expect(await screen.findByText("Mert Kaya")).toBeTruthy();
  });

  test("the venue search narrows the loaded posts", async () => {
    const backend = fakeBackend();
    await renderAs(ECE, backend.serviceFor(ECE.id), <ActivityFeedScreen />);
    await screen.findByText(plans(2));

    await fireEvent.changeText(screen.getByLabelText("Search campus venues"), "library");

    expect(screen.getByText(plans(1))).toBeTruthy();
    expect(screen.queryByText("Ada Demir")).toBeNull();
  });

  test("loads the next page with the cursor", async () => {
    const backend = fakeBackend();
    const service = backend.serviceFor(ECE.id);
    const [first, second] = (await service.getFeed({})).items;
    service.getFeed.mockReset();
    service.getFeed
      .mockResolvedValueOnce({ items: [first], nextCursor: "cursor-1", hasMore: true })
      .mockResolvedValueOnce({ items: [second], nextCursor: null, hasMore: false });
    await renderAs(ECE, service, <ActivityFeedScreen />);
    expect(await screen.findByText(plans(1))).toBeTruthy();

    await fireEvent.press(screen.getByRole("button", { name: "Show more plans" }));

    expect(service.getFeed).toHaveBeenLastCalledWith({ cursor: "cursor-1" });
    expect(await screen.findByText(plans(2))).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Show more plans" })).toBeNull();
  });

  test("shows an error with a retry when the feed can't be loaded", async () => {
    const backend = fakeBackend();
    const service = backend.serviceFor(ECE.id);
    service.getFeed.mockRejectedValueOnce(joinActivityError("NETWORK"));
    await renderAs(ECE, service, <ActivityFeedScreen />);

    expect(await screen.findByText("Can’t reach CampusMatcher. Check your connection and try again.")).toBeTruthy();
    await fireEvent.press(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByText(plans(2))).toBeTruthy();
  });

  test("a host whose profile can't be read is shown as an İTÜ member", async () => {
    const backend = fakeBackend();
    const service = backend.serviceFor(ECE.id);
    service.getMember.mockRejectedValue(joinActivityError("not-found"));
    await renderAs(ECE, service, <ActivityFeedScreen />);

    expect(await screen.findByText(plans(2))).toBeTruthy();
    expect(screen.getAllByText("İTÜ member")).toHaveLength(2);
  });
});

describe("join requests (FR-13)", () => {
  const openDetail = async (service: JoinActivityService, activityId: string) => {
    mockParams = { activityId, tab: "Sent" };
    await renderAs(ECE, service, <><ActivityFeedScreen /><ActivityDetailScreen /><RequestsScreen /></>);
    await screen.findByText(plans(2));
  };

  test("sending a request posts the message and lists it under Sent", async () => {
    const backend = fakeBackend();
    const service = backend.serviceFor(ECE.id);
    await openDetail(service, "11");

    await fireEvent.changeText(screen.getByLabelText("Message"), "  Can I join you?  ");
    await fireEvent.press(screen.getByRole("button", { name: /Send join request/ }));

    expect(service.sendJoinRequest).toHaveBeenCalledWith(11, "  Can I join you?  ");
    expect(mockNavigate).toHaveBeenCalledWith("Requests", { tab: "Sent" });
    expect(await screen.findByText("“Can I join you?”")).toBeTruthy();
    expect(screen.getByText("To Ada Demir")).toBeTruthy();
    // The detail now says the request is on its way.
    expect(screen.getByText("Request sent")).toBeTruthy();
  });

  test("a request the server already has shows the 'Request sent' state", async () => {
    const backend = fakeBackend();
    const service = backend.serviceFor(ECE.id);
    service.sendJoinRequest.mockRejectedValueOnce(joinActivityError("duplicate"));
    await openDetail(service, "11");

    await fireEvent.press(screen.getByRole("button", { name: /Send join request/ }));

    expect(await screen.findByText("Request sent")).toBeTruthy();
    expect(mockNavigate).not.toHaveBeenCalledWith("Requests", { tab: "Sent" });
  });

  test("a post matched in the meantime can no longer be requested", async () => {
    const backend = fakeBackend();
    const service = backend.serviceFor(ECE.id);
    await openDetail(service, "11");
    backend.posts[0].status = "MATCHED";

    await fireEvent.press(screen.getByRole("button", { name: /Send join request/ }));

    expect(await screen.findByText("This plan is already matched")).toBeTruthy();
  });

  test("a network error keeps the message so it can be sent again", async () => {
    const backend = fakeBackend();
    const service = backend.serviceFor(ECE.id);
    service.sendJoinRequest.mockRejectedValueOnce(joinActivityError("NETWORK"));
    await openDetail(service, "11");

    await fireEvent.changeText(screen.getByLabelText("Message"), "Hi Ada!");
    await fireEvent.press(screen.getByRole("button", { name: /Send join request/ }));

    expect(await screen.findByText("Can’t reach CampusMatcher. Check your connection and try again.")).toBeTruthy();
    expect(screen.getByLabelText("Message").props.value).toBe("Hi Ada!");
    await fireEvent.press(screen.getByRole("button", { name: /Send join request/ }));
    expect(await screen.findByText("“Hi Ada!”")).toBeTruthy();
  });

  test("the member's own post opens from their post list", async () => {
    const backend = fakeBackend();
    mockParams = { activityId: "13" };
    await renderAs(ECE, backend.serviceFor(ECE.id), <ActivityDetailScreen />);

    expect(await screen.findByText("This is your plan")).toBeTruthy();
    expect(screen.queryByRole("button", { name: /Send join request/ })).toBeNull();
  });

  test("an unknown post shows 'Plan not found'", async () => {
    const backend = fakeBackend();
    mockParams = { activityId: "999" };
    await renderAs(ECE, backend.serviceFor(ECE.id), <ActivityDetailScreen />);

    expect(await screen.findByText("Plan not found")).toBeTruthy();
  });
});

describe("sent requests and changed statuses", () => {
  async function withRequest(status: JoinRequestBody["status"]) {
    const backend = fakeBackend();
    await backend.serviceFor(ECE.id).sendJoinRequest(11, "Hi Ada!");
    backend.requests[0].status = status;
    return backend;
  }

  test("the Sent tab lists earlier requests with their status when the app reopens", async () => {
    const backend = await withRequest("ACCEPTED");
    mockParams = { tab: "Sent" };
    await renderAs(ECE, backend.serviceFor(ECE.id), <RequestsScreen />);

    expect(await screen.findByText("“Hi Ada!”")).toBeTruthy();
    expect(screen.getByText("ACCEPTED")).toBeTruthy();
    // The matched post is no longer in the feed; its details come with the request.
    expect(screen.getByText("Gym · Ayazağa Campus Gym")).toBeTruthy();
    expect(screen.getByText("Today · 18:30–19:30")).toBeTruthy();
    expect(screen.getByText("To Ada Demir")).toBeTruthy();

    await fireEvent.press(screen.getByRole("button", { name: "View Ada Demir's profile" }));
    expect(mockNavigate).toHaveBeenCalledWith("MemberProfile", { memberId: "2" });
  });

  test("no plan details are made up when the API doesn't send them", async () => {
    const backend = await withRequest("PENDING");
    const service = backend.serviceFor(ECE.id);
    service.getSentRequests.mockResolvedValueOnce([{ ...backend.requests[0] }]);
    mockParams = { tab: "Sent" };
    await renderAs(ECE, service, <RequestsScreen />);

    expect(await screen.findByText("Plan details aren’t available")).toBeTruthy();
  });

  test("a failed Sent list can be loaded again", async () => {
    const backend = await withRequest("PENDING");
    const service = backend.serviceFor(ECE.id);
    service.getSentRequests.mockRejectedValueOnce(joinActivityError("NETWORK"));
    mockParams = { tab: "Sent" };
    await renderAs(ECE, service, <RequestsScreen />);

    await fireEvent.press(await screen.findByRole("button", { name: "Try again" }));
    expect(await screen.findByText("“Hi Ada!”")).toBeTruthy();
  });

  test("a cancelled match doesn't crash the owner's inbox", async () => {
    const backend = await withRequest("CANCELLED");
    await renderAs(ADA, backend.serviceFor(ADA.id), <RequestsScreen />);

    expect(await screen.findByText("CANCELLED")).toBeTruthy();
    expect(screen.getByText("This match was cancelled.")).toBeTruthy();
    expect(screen.queryByRole("button", { name: /^Accept/ })).toBeNull();
  });

  test.each(["REJECTED", "CANCELLED"] as const)("a member can ask again after %s", async (status) => {
    const backend = await withRequest(status);
    mockParams = { activityId: "11" };
    await renderAs(ECE, backend.serviceFor(ECE.id), <><ActivityFeedScreen /><ActivityDetailScreen /></>);
    await screen.findByText(plans(2));

    await fireEvent.press(await screen.findByRole("button", { name: /Send join request/ }));

    expect(await screen.findByText("Request sent")).toBeTruthy();
    expect(backend.requests.map((request) => request.status)).toEqual(["PENDING", status]);
  });

  test("a pending request sent before the app reopened still blocks a second one", async () => {
    const backend = await withRequest("PENDING");
    mockParams = { activityId: "11" };
    await renderAs(ECE, backend.serviceFor(ECE.id), <><ActivityFeedScreen /><ActivityDetailScreen /></>);

    expect(await screen.findByText("Request sent")).toBeTruthy();
    expect(screen.queryByRole("button", { name: /Send join request/ })).toBeNull();
  });
});

describe("opening the activity chat (WBS-6.2b)", () => {
  test.each(["PENDING", "ACCEPTED", "REJECTED", "CANCELLED"] as const)(
    "a %s request opens its chat from the Sent tab",
    async (status) => {
      const backend = fakeBackend();
      const request = await backend.serviceFor(ECE.id).sendJoinRequest(11, "Hi Ada!");
      backend.requests[0].status = status;
      mockParams = { tab: "Sent" };
      await renderAs(ECE, backend.serviceFor(ECE.id), <RequestsScreen />);

      await fireEvent.press(await screen.findByRole("button", { name: "Open activity chat" }));

      expect(mockNavigate).toHaveBeenCalledWith("Chat", { requestId: String(request.id), chatId: String(request.chat_id) });
    },
  );

  test("the owner opens a pending request's chat before answering", async () => {
    const backend = fakeBackend();
    const request = await backend.serviceFor(ECE.id).sendJoinRequest(11, "Hi Ada!");
    await renderAs(ADA, backend.serviceFor(ADA.id), <RequestsScreen />);

    await fireEvent.press(await screen.findByRole("button", { name: "Open activity chat" }));

    expect(mockNavigate).toHaveBeenCalledWith("Chat", { requestId: String(request.id), chatId: String(request.chat_id) });
  });

  test("a request without a chat shows no chat button", async () => {
    const backend = fakeBackend();
    await backend.serviceFor(ECE.id).sendJoinRequest(11, "Hi Ada!");
    backend.requests[0].chat_id = null;
    mockParams = { tab: "Sent" };
    await renderAs(ECE, backend.serviceFor(ECE.id), <RequestsScreen />);

    expect(await screen.findByText("“Hi Ada!”")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Open activity chat" })).toBeNull();
  });
});

describe("request inbox (FR-14, FR-15)", () => {
  /** Ece and Mert both ask to join Ada's gym post. */
  async function withTwoRequests() {
    const backend = fakeBackend();
    await backend.serviceFor(ECE.id).sendJoinRequest(11, "Hi! Mind if I join?");
    await backend.serviceFor(MERT.id).sendJoinRequest(11, "I can spot you.");
    return backend;
  }

  test("the owner sees each request with its message and requester", async () => {
    const backend = await withTwoRequests();
    await renderAs(ADA, backend.serviceFor(ADA.id), <RequestsScreen />);

    expect(await screen.findByText("Ece Yılmaz")).toBeTruthy();
    expect(screen.getByText("Architecture · İTÜ member")).toBeTruthy();
    expect(screen.getByText("“Hi! Mind if I join?”")).toBeTruthy();
    expect(screen.getByText("Mert Kaya")).toBeTruthy();
    expect(screen.getAllByText("PENDING")).toHaveLength(2);
    expect(screen.getAllByText("Gym · Ayazağa Campus Gym")).toHaveLength(2);
  });

  test("accepting one request declines the other and closes the post", async () => {
    const backend = await withTwoRequests();
    const service = backend.serviceFor(ADA.id);
    await renderAs(ADA, service, <RequestsScreen />);
    await screen.findByText("Ece Yılmaz");

    const eceRequest = backend.requests.find((request) => request.requester_id === ECE.id)!;
    const accept = screen.getAllByRole("button", { name: /^Accept/ });
    // Newest first: Mert's request, then Ece's.
    await fireEvent.press(accept[1]);

    expect(service.acceptRequest).toHaveBeenCalledWith(eceRequest.id);
    expect(await screen.findByText("ACCEPTED")).toBeTruthy();
    expect(screen.getByText("DECLINED")).toBeTruthy();
    expect(screen.getByText("You’re matched for this plan.")).toBeTruthy();
    expect(screen.queryByRole("button", { name: /^Accept/ })).toBeNull();
    expect(backend.posts[0].status).toBe("MATCHED");
    // As in demo mode, the chat with the new match opens.
    expect(mockNavigate).toHaveBeenCalledWith("Chat", { requestId: String(eceRequest.id), chatId: String(eceRequest.chat_id) });
  });

  test("declining a request leaves the other one pending", async () => {
    const backend = await withTwoRequests();
    const service = backend.serviceFor(ADA.id);
    await renderAs(ADA, service, <RequestsScreen />);
    await screen.findByText("Ece Yılmaz");

    await fireEvent.press(screen.getAllByRole("button", { name: "Decline" })[0]);

    expect(service.rejectRequest).toHaveBeenCalled();
    expect(await screen.findByText("DECLINED")).toBeTruthy();
    expect(screen.getAllByText("PENDING")).toHaveLength(1);
  });

  test("a failed answer shows the reason and reloads the inbox", async () => {
    const backend = await withTwoRequests();
    const service = backend.serviceFor(ADA.id);
    service.acceptRequest.mockRejectedValueOnce(joinActivityError("REQUEST_NOT_PENDING"));
    await renderAs(ADA, service, <RequestsScreen />);
    await screen.findByText("Ece Yılmaz");

    await fireEvent.press(screen.getAllByRole("button", { name: /^Accept/ })[0]);

    expect(await screen.findByText("This request was already answered.")).toBeTruthy();
    expect(service.getMyActivities).toHaveBeenCalledTimes(2);
    expect(mockNavigate).not.toHaveBeenCalledWith("Chat", expect.anything());
  });

  test("declining a request does not open its chat", async () => {
    const backend = await withTwoRequests();
    await renderAs(ADA, backend.serviceFor(ADA.id), <RequestsScreen />);
    await screen.findByText("Ece Yılmaz");

    await fireEvent.press(screen.getAllByRole("button", { name: "Decline" })[0]);

    expect(await screen.findByText("DECLINED")).toBeTruthy();
    expect(mockNavigate).not.toHaveBeenCalledWith("Chat", expect.anything());
  });

  test("an owner with no requests sees the empty inbox", async () => {
    const backend = fakeBackend();
    await renderAs(ADA, backend.serviceFor(ADA.id), <RequestsScreen />);

    expect(await screen.findByText("No incoming requests yet.")).toBeTruthy();
  });
});

test("WBS-5.3b done: a member finds a post with filters, sends a request, and the owner accepts it", async () => {
  const backend = fakeBackend();

  // Ece filters the feed to the gym and opens Ada's post.
  mockParams = { activityId: "11", tab: "Sent" };
  const ece = await renderAs(ECE, backend.serviceFor(ECE.id), <><ActivityFeedScreen /><ActivityDetailScreen /></>);
  await screen.findByText(plans(2));
  await fireEvent.press(screen.getByRole("button", { name: "Gym" }));
  await fireEvent.press(screen.getByRole("button", { name: "After 18:00" }));
  expect(await screen.findByText(plans(1))).toBeTruthy();
  expect(screen.getByLabelText("Gym at Ayazağa Campus Gym, Today 18:30–19:30")).toBeTruthy();

  await fireEvent.changeText(screen.getByLabelText("Message"), "Hi Ada, can I join?");
  await fireEvent.press(screen.getByRole("button", { name: /Send join request/ }));
  expect(await screen.findByText("Request sent")).toBeTruthy();
  await ece.unmount();

  // Ada accepts it from her inbox.
  mockParams = undefined;
  await renderAs(ADA, backend.serviceFor(ADA.id), <RequestsScreen />);
  expect(await screen.findByText("“Hi Ada, can I join?”")).toBeTruthy();
  await fireEvent.press(screen.getByRole("button", { name: /^Accept/ }));
  expect(await screen.findByText("ACCEPTED")).toBeTruthy();
  expect(backend.requests[0].status).toBe("ACCEPTED");
});

describe("changing plans (FR-26, FR-27, US-17)", () => {
  /** Ece asked to join Ada's gym post at 18:30 today; it is 10:00 now. */
  async function withRequest(accepted: boolean) {
    const backend = fakeBackend();
    const request = await backend.serviceFor(ECE.id).sendJoinRequest(11, "Hi! Mind if I join?");
    if (accepted) await backend.serviceFor(ADA.id).acceptRequest(request.id);
    return { backend, request };
  }

  test("a requester withdraws a pending request after confirming", async () => {
    const { backend, request } = await withRequest(false);
    const service = backend.serviceFor(ECE.id);
    mockParams = { tab: "Sent" };
    await renderAs(ECE, service, <RequestsScreen />);

    await fireEvent.press(await screen.findByRole("button", { name: "Withdraw request" }));
    expect(alertSpy).toHaveBeenCalledWith("Withdraw your request?", expect.any(String), expect.any(Array));
    await pressAlertButton("Keep it");
    expect(service.withdrawRequest).not.toHaveBeenCalled();

    await fireEvent.press(screen.getByRole("button", { name: "Withdraw request" }));
    await pressAlertButton("Withdraw");

    expect(service.withdrawRequest).toHaveBeenCalledWith(request.id);
    expect(await screen.findByText("No sent requests yet.")).toBeTruthy();
    expect(backend.requests).toHaveLength(0);
  });

  test("withdrawing the last request while the list reloads doesn't leave it loading", async () => {
    const { backend } = await withRequest(false);
    const service = backend.serviceFor(ECE.id);
    mockParams = { tab: "Sent" };
    const tree = () => renderTree(ECE, service, <RequestsScreen />);
    const view = await render(tree());
    await fireEvent.press(await screen.findByRole("button", { name: "Withdraw request" }));
    // The member comes back to the screen; this reload is still running when the withdrawal ends.
    service.getSentRequests.mockReturnValueOnce(new Promise(() => undefined));
    mockParams = { tab: "Sent" };
    await view.rerender(tree());

    await pressAlertButton("Withdraw");

    expect(await screen.findByText("No sent requests yet.")).toBeTruthy();
    expect(screen.queryByText("Loading your requests…")).toBeNull();
  });

  test("a request answered meanwhile can't be withdrawn, and the list shows the answer", async () => {
    const { backend, request } = await withRequest(false);
    const service = backend.serviceFor(ECE.id);
    mockParams = { tab: "Sent" };
    await renderAs(ECE, service, <RequestsScreen />);
    await fireEvent.press(await screen.findByRole("button", { name: "Withdraw request" }));
    await backend.serviceFor(ADA.id).rejectRequest(request.id);

    await pressAlertButton("Withdraw");

    expect(await screen.findByText("This request was already answered.")).toBeTruthy();
    expect(await screen.findByText("DECLINED")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Withdraw request" })).toBeNull();
  });

  test("the owner cancels a match: the requester is told and the post opens again", async () => {
    const { backend, request } = await withRequest(true);
    const service = backend.serviceFor(ADA.id);
    await renderAs(ADA, service, <RequestsScreen />);

    await fireEvent.press(await screen.findByRole("button", { name: "Cancel match" }));
    expect(alertSpy).toHaveBeenLastCalledWith(
      "Cancel this match?",
      "Ece Yılmaz is told, and your plan is open for new requests again.",
      expect.any(Array),
    );
    await pressAlertButton("Cancel match");

    expect(service.cancelMatch).toHaveBeenCalledWith(500 + request.id);
    expect(await screen.findByText("CANCELLED")).toBeTruthy();
    expect(screen.getByText("This match was cancelled.")).toBeTruthy();
    expect(backend.posts[0].status).toBe("OPEN");
  });

  test("the requester cancels a match and can ask to join the open post again", async () => {
    const { backend } = await withRequest(true);
    const service = backend.serviceFor(ECE.id);
    mockParams = { tab: "Sent", activityId: "11" };
    await renderAs(ECE, service, <><RequestsScreen /><ActivityDetailScreen /></>);
    await screen.findByText("You’re matched for this plan.");
    expect(screen.getByText("This plan is already matched")).toBeTruthy();

    await fireEvent.press(screen.getByRole("button", { name: "Cancel match" }));
    expect(alertSpy.mock.calls.at(-1)?.[1]).toBe("Ada Demir is told, and the plan is open for others again.");
    await pressAlertButton("Cancel match");

    expect(await screen.findByText("This match was cancelled.")).toBeTruthy();
    expect(await screen.findByRole("button", { name: /Send join request/ })).toBeTruthy();
  });

  test("the notification of a cancelled match opens Incoming for the owner and Sent for the requester", async () => {
    const { backend } = await withRequest(true);
    await backend.serviceFor(ECE.id).cancelMatch(backend.requests[0].match_id!);
    const isSelected = (name: string) => screen.getByRole("button", { name }).props.accessibilityState.selected;

    mockParams = { tab: "Sent", activityId: "11" };
    const owner = await renderAs(ADA, backend.serviceFor(ADA.id), <RequestsScreen />);
    expect(await screen.findByText("This match was cancelled.")).toBeTruthy();
    expect(isSelected("Incoming")).toBe(true);
    // The member can still open the other tab afterwards.
    await fireEvent.press(screen.getByRole("button", { name: "Sent" }));
    expect(await screen.findByText("No sent requests yet.")).toBeTruthy();
    expect(isSelected("Sent")).toBe(true);
    await owner.unmount();

    await renderAs(ECE, backend.serviceFor(ECE.id), <RequestsScreen />);
    expect(await screen.findByText("This match was cancelled.")).toBeTruthy();
    expect(isSelected("Sent")).toBe(true);
  });

  test("a match can't be cancelled once the plan has started", async () => {
    const { backend } = await withRequest(true);
    backend.posts[0].start_time = "09:30:00";
    await renderAs(ADA, backend.serviceFor(ADA.id), <RequestsScreen />);

    expect(await screen.findByText("You’re matched for this plan.")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Cancel match" })).toBeNull();
  });

  test("a refused cancellation shows the reason and reloads the list", async () => {
    const { backend } = await withRequest(true);
    const service = backend.serviceFor(ADA.id);
    service.cancelMatch.mockRejectedValueOnce(joinActivityError("ACTIVITY_STARTED"));
    await renderAs(ADA, service, <RequestsScreen />);
    await fireEvent.press(await screen.findByRole("button", { name: "Cancel match" }));
    await pressAlertButton("Cancel match");

    expect(await screen.findByText("This plan has already started, so the match can’t be cancelled.")).toBeTruthy();
    expect(service.getMyActivities).toHaveBeenCalledTimes(2);
  });
});

describe("API client", () => {
  const ok = <T,>(data: T) => Promise.resolve({ data } as AxiosResponse<T>);

  function httpError(status: number, code?: string) {
    const config = { headers: {} } as InternalAxiosRequestConfig;
    const response = { status, data: code ? { detail: { code, message: code } } : {}, headers: {}, config, statusText: "" };
    return new AxiosError("Request failed", "ERR_BAD_REQUEST", config, {}, response as AxiosResponse);
  }

  test("sends the feed filters and the cursor as query parameters", async () => {
    const client = { get: jest.fn(() => ok({ items: [], next_cursor: "next", has_more: true })), post: jest.fn() };
    const page = await createJoinActivityService(client).getFeed({ category: "Gym", from: 18, to: 24, cursor: "abc" });

    expect(client.get).toHaveBeenCalledWith("/activities", { params: { category: "Gym", from: 18, to: 24, cursor: "abc" } });
    expect(page).toEqual({ items: [], nextCursor: "next", hasMore: true });
  });

  test("uses the join request endpoints", async () => {
    const client = { get: jest.fn(), post: jest.fn(() => ok({})) };
    const service = createJoinActivityService(client);

    await service.sendJoinRequest(11, "  Hello  ");
    await service.acceptRequest(5);
    await service.rejectRequest(6);

    expect(client.post).toHaveBeenNthCalledWith(1, "/activities/11/requests", { request_message: "Hello" });
    expect(client.post).toHaveBeenNthCalledWith(2, "/requests/5/accept");
    expect(client.post).toHaveBeenNthCalledWith(3, "/requests/6/reject");
  });

  test("uses the withdraw and cancel endpoints", async () => {
    const client = { get: jest.fn(), post: jest.fn(() => ok({})), delete: jest.fn(() => ok({})) };
    const service = createJoinActivityService(client);

    await service.withdrawRequest(5);
    await service.cancelMatch(9);

    expect(client.delete).toHaveBeenCalledWith("/requests/5");
    expect(client.post).toHaveBeenCalledWith("/matches/9/cancel");
  });

  test("reads a host's name from their public profile", async () => {
    const client = {
      get: jest.fn(() => ok({ user_id: 2, display_name: null, faculty: "Faculty of Science", department: null })),
      post: jest.fn(),
    };
    expect(await createJoinActivityService(client).getMember(2)).toEqual({ name: "İTÜ member", department: "Faculty of Science" });
    expect(client.get).toHaveBeenCalledWith("/users/2/profile");
  });

  test("maps the API's error codes", () => {
    expect(toJoinActivityError(httpError(409, "REQUEST_ALREADY_EXISTS")).code).toBe("duplicate");
    expect(toJoinActivityError(httpError(409, "ACTIVITY_NOT_OPEN")).code).toBe("closed");
    expect(toJoinActivityError(httpError(403, "CANNOT_REQUEST_OWN_ACTIVITY")).code).toBe("own-post");
    expect(toJoinActivityError(httpError(403, "JOIN_REQUEST_NOT_ALLOWED")).code).toBe("not-found");
    expect(toJoinActivityError(httpError(404, "ACTIVITY_NOT_FOUND")).code).toBe("not-found");
    expect(toJoinActivityError(httpError(409, "ACTIVITY_STARTED")).code).toBe("ACTIVITY_STARTED");
    expect(toJoinActivityError(httpError(409, "MATCH_NOT_ACTIVE")).code).toBe("MATCH_NOT_ACTIVE");
    expect(toJoinActivityError(httpError(404, "MATCH_NOT_FOUND")).code).toBe("MATCH_NOT_ACTIVE");
    expect(toJoinActivityError(httpError(429, "RATE_LIMITED")).message).toBe("Too many requests. Wait a moment and try again.");
    expect(toJoinActivityError(httpError(401)).code).toBe("SESSION_EXPIRED");
    expect(toJoinActivityError(httpError(422)).code).toBe("INVALID_REQUEST");
    expect(toJoinActivityError(new AxiosError("Network Error", "ERR_NETWORK")).code).toBe("NETWORK");
  });
});

describe("mapping", () => {
  test("dates and time windows read like the prototype", () => {
    expect(dateLabel("2026-12-08", TODAY)).toBe("Today");
    expect(dateLabel("2026-12-09", TODAY)).toBe("Tomorrow");
    expect(dateLabel("2026-12-12", TODAY)).toBe("Sat 12 Dec");
    expect(dateLabel("2027-01-01", TODAY)).toBe("Fri 1 Jan");
    expect(timeLabel("09:00:00", "10:30:00")).toBe("09:00–10:30");
  });

  test("a feed item becomes a card with the host's initials", () => {
    const item: FeedItemBody = {
      id: 5, owner_id: 9, category: "cafeteria", venue: "Central Cafeteria",
      planned_date: "2026-12-08", start_time: "19:00:00", end_time: "20:00:00", note: null,
    };
    expect(fromFeedItem(item, { name: "İpek Şahin", department: "" }, TODAY)).toMatchObject({
      id: "5", hostId: "9", category: "Cafeteria", host: "İpek Şahin", initials: "İŞ",
      date: "Today", time: "19:00–20:00", period: "Evening", note: "", status: "open",
    });
  });
});
