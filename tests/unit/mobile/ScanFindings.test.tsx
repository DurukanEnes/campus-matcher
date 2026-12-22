import { act, render, screen } from "@testing-library/react-native";
import { AppState } from "react-native";
import { AxiosError, type AxiosResponse, type InternalAxiosRequestConfig } from "axios";
import * as Notifications from "expo-notifications";
import { ActivityApiError, toActivityApiError } from "../../../mobile/src/activities/activityService";
import { AuthError } from "../../../mobile/src/auth/types";
import { ChatApiProvider } from "../../../mobile/src/chat/ChatContext";
import { ChatConnection, type ChatService, type ChatSocket, type ChatView } from "../../../mobile/src/chat/chatService";
import { JoinActivityProvider, useJoinActivityApi, type JoinActivityApi } from "../../../mobile/src/joinActivity/JoinActivityContext";
import { createJoinActivityService, joinActivityError } from "../../../mobile/src/joinActivity/joinActivityService";
import { expoNotificationSource } from "../../../mobile/src/notifications/expoNotifications";
import { PrototypeProvider } from "../../../mobile/src/prototype/PrototypeData";
import { authErrorMessage } from "../../../mobile/src/screens/AuthScreens";
import ChatScreen from "../../../mobile/src/screens/ChatScreen";
import CreateActivityScreen from "../../../mobile/src/screens/CreateActivityScreen";

// Regression tests for the defects found in the scan of 22 December 2026.

let mockParams: Record<string, string> | undefined;
jest.mock("@react-navigation/native", () => ({
  useNavigation: () => ({ navigate: jest.fn(), goBack: jest.fn() }),
  useRoute: () => ({ params: mockParams }),
}));
jest.mock("expo-notifications", () => ({
  getLastNotificationResponseAsync: jest.fn(),
  clearLastNotificationResponse: jest.fn(),
  addNotificationResponseReceivedListener: jest.fn(),
}));

function httpError(status: number) {
  return new AxiosError("failed", undefined, {} as InternalAxiosRequestConfig, null, { status, data: {} } as AxiosResponse);
}

// ---- Join Activity ----------------------------------------------------------

let api: JoinActivityApi;
function Grab() {
  api = useJoinActivityApi()!;
  return null;
}

const POST = { id: 11, owner_id: 2, owner_name: "Ada", category: "Gym", venue: "Gym A", planned_date: "2026-12-09", start_time: "18:00:00", end_time: "19:00:00", note: "Leg day" };
const sentRequest = (id: number, status: string, activity: object) => ({ id, activity_id: 11, requester_id: 1, request_message: "Hi", status, created_at: "", responded_at: null, activity });

async function openJoinActivity(service: object, now: () => Date) {
  await render(
    <PrototypeProvider>
      <JoinActivityProvider service={service as never} me={{ id: 1, name: "Me", department: "" }} today={now}>
        <Grab />
      </JoinActivityProvider>
    </PrototypeProvider>,
  );
}

test("a sent request shows the plan as it is now, not as the feed showed it", async () => {
  let now = new Date(2026, 11, 8, 10, 0);
  const { note: _note, ...details } = { ...POST, venue: "Gym B", start_time: "20:00:00", end_time: "21:00:00" };
  await openJoinActivity(
    {
      getFeed: async () => ({ items: [POST], nextCursor: null, hasMore: false }),
      // Newest first: accepted after an earlier decline.
      getSentRequests: async () => [sentRequest(2, "ACCEPTED", details), sentRequest(1, "REJECTED", details)],
    },
    () => now,
  );
  await act(async () => api.loadFeed({}));
  expect(api.activities["11"]).toMatchObject({ venue: "Gym A", date: "Tomorrow" });
  now = new Date(2026, 11, 9, 10, 0);
  await act(async () => api.loadSent());
  expect(api.activities["11"]).toMatchObject({ venue: "Gym B", time: "20:00–21:00", date: "Today", note: "Leg day", status: "matched" });
});

test("a post that comes back to the feed after an unblock can be requested again", async () => {
  await openJoinActivity(
    {
      getFeed: async () => ({ items: [POST], nextCursor: null, hasMore: false }),
      sendJoinRequest: async () => {
        throw joinActivityError("not-found");
      },
    },
    () => new Date(2026, 11, 8),
  );
  await act(async () => void (await api.sendRequest("11", "Hi")));
  expect(api.outcomes["11"]).toBe("not-found");
  await act(async () => api.loadFeed({}));
  expect(api.outcomes["11"]).toBeUndefined();
});

test("the inbox is one request, and an older server is asked post by post", async () => {
  const get = jest.fn(async (url: string) => {
    if (url === "/requests/incoming") throw httpError(405);
    return { data: [] };
  });
  const service = createJoinActivityService({ get, post: jest.fn(), delete: jest.fn() } as never);
  await expect(service.getInbox!()).resolves.toBeNull();
  get.mockImplementation(async () => {
    throw httpError(500);
  });
  await expect(service.getInbox!()).rejects.toMatchObject({ code: "UNKNOWN" });

  const request = { ...sentRequest(5, "PENDING", POST), requester_id: 3, requester_profile: { full_name: "Mert", faculty: null, department: null } };
  const inbox = {
    getMyActivities: async () => [{ ...POST, venue: { id: 1, name: "Gym A" }, status: "OPEN" }],
    getBlockedMemberIds: async () => [],
    getInbox: jest.fn(async (): Promise<unknown> => [request]),
    getIncomingRequests: jest.fn(async () => [request]),
  };
  await openJoinActivity(inbox, () => new Date(2026, 11, 8));
  await act(async () => api.loadIncoming());
  expect(api.incoming.requests.map((item) => item.id)).toEqual(["5"]);
  expect(inbox.getIncomingRequests).not.toHaveBeenCalled();
  inbox.getInbox.mockResolvedValue(null);
  await act(async () => api.loadIncoming());
  expect(inbox.getIncomingRequests).toHaveBeenCalledTimes(1);
  expect(api.incoming.requests).toHaveLength(1);
});

// ---- Chat ---------------------------------------------------------------------

type Fake = ChatSocket & { sent: { type: string; client_message_id?: string }[]; closed: boolean };

function chat() {
  const sockets: Fake[] = [];
  const service: ChatService = {
    getStatus: async (chatId) => ({ chat_id: chatId, can_write: true, reason_code: null }),
    getMessages: async () => [],
    accessToken: () => "token",
    openSocket: () => {
      const socket: Fake = {
        sent: [],
        closed: false,
        send(data) {
          this.sent.push(JSON.parse(data));
        },
        close() {
          this.closed = true;
        },
        onopen: null,
        onmessage: null,
        onclose: null,
        onerror: null,
      };
      sockets.push(socket);
      return socket;
    },
  };
  const push = (frame: object) => sockets.at(-1)!.onmessage?.({ data: JSON.stringify(frame) });
  const accept = () => {
    sockets.at(-1)!.onopen?.();
    push({ type: "auth_ok" });
  };
  return { sockets, service, push, accept };
}

const settle = () => new Promise<void>((resolve) => setTimeout(resolve, 0));

async function liveConnection() {
  const fake = chat();
  let view!: ChatView;
  const timers: (() => void)[] = [];
  const connection = new ChatConnection({
    chatId: 7,
    meId: 1,
    service: fake.service,
    onChange: (next) => (view = next),
    schedule: (run) => {
      timers.push(run);
      return () => timers.splice(timers.indexOf(run), 1);
    },
  });
  connection.start();
  await settle();
  fake.accept();
  return { ...fake, connection, timers, view: () => view };
}

test("in the background the chat has no socket, so the server sends push notifications", async () => {
  const { connection, sockets, accept, timers, view } = await liveConnection();
  connection.pause();
  expect(sockets[0].closed).toBe(true);
  sockets[0].onclose?.({ code: 1000 });
  expect(timers).toHaveLength(0);
  connection.send("Written while away");
  connection.resume();
  expect(sockets).toHaveLength(2);
  accept();
  expect(view().status).toBe("live");
  expect(sockets[1].sent.filter((frame) => frame.type === "message")).toHaveLength(1);
});

test("a chat left in the background while it loads connects only when the app is back", async () => {
  const fake = chat();
  const connection = new ChatConnection({ chatId: 7, meId: 1, service: fake.service, onChange: () => undefined });
  connection.start();
  connection.pause();
  await settle();
  expect(fake.sockets).toHaveLength(0);
  connection.resume();
  expect(fake.sockets).toHaveLength(1);
  connection.stop();
  connection.pause();
  connection.resume();
  expect(fake.sockets).toHaveLength(1);
});

test("a message the read-only chat did not take is named, unless it was stored after all", async () => {
  const { connection, sockets, push, view } = await liveConnection();
  connection.send("See you there");
  push({ type: "chat_read_only" });
  expect(view()).toMatchObject({ canWrite: false, messages: [], error: "Not sent: “See you there”" });
  const clientId = sockets[0].sent.at(-1)!.client_message_id;
  push({ type: "ack", duplicate: false, message: { id: 4, chat_id: 7, sender_id: 1, content: "See you there", client_message_id: clientId, created_at: "2026-12-12T10:00:00Z" } });
  expect(view().error).toBeNull();
});

test("the chat screen follows the app state, and a draft stays in its own chat", async () => {
  const listeners: ((state: string) => void)[] = [];
  const remove = jest.fn();
  const spy = jest.spyOn(AppState, "addEventListener").mockImplementation(((_type: string, listener: (state: string) => void) => {
    listeners.push(listener);
    return { remove };
  }) as never);
  const { fireEvent } = jest.requireActual("@testing-library/react-native");
  const fake = chat();
  const join = { getMyActivities: async () => [], getBlockedMemberIds: async () => [], getInbox: async () => [], getSentRequests: async () => [] };
  const tree = () => (
    <PrototypeProvider>
      <JoinActivityProvider service={join as never} me={{ id: 1, name: "Me", department: "" }}>
        <ChatApiProvider value={{ service: fake.service, meId: 1 }}>
          <ChatScreen />
        </ChatApiProvider>
      </JoinActivityProvider>
    </PrototypeProvider>
  );
  mockParams = { requestId: "100", chatId: "7" };
  const view = await render(tree());
  await act(async () => fake.accept());
  await act(async () => listeners.at(-1)!("inactive"));
  expect(fake.sockets[0].closed).toBe(false);
  await act(async () => listeners.at(-1)!("background"));
  expect(fake.sockets[0].closed).toBe(true);
  await act(async () => listeners.at(-1)!("active"));
  await act(async () => fake.accept());

  const input = () => screen.getByPlaceholderText(/message/i);
  await fireEvent.changeText(input(), "Only for Ada");
  expect(input().props.value).toBe("Only for Ada");
  mockParams = { requestId: "200", chatId: "8" };
  await view.rerender(tree());
  await act(async () => fake.accept());
  expect(input().props.value).toBe("");
  expect(remove).toHaveBeenCalled();
  spy.mockRestore();
});

// ---- Notifications, forms, messages -----------------------------------------

test("a handled notification tap is forgotten, so the next sign-in does not open it again", async () => {
  const response = { notification: { request: { content: { data: { type: "MESSAGE" } } } } };
  const clear = Notifications.clearLastNotificationResponse as jest.Mock;
  (Notifications.getLastNotificationResponseAsync as jest.Mock).mockResolvedValue(response);
  await expect(expoNotificationSource.getInitialData()).resolves.toEqual({ type: "MESSAGE" });
  expect(clear).toHaveBeenCalledTimes(1);

  clear.mockImplementation(() => {
    throw new Error("not available");
  });
  const onTap = jest.fn();
  expoNotificationSource.subscribe(onTap);
  (Notifications.addNotificationResponseReceivedListener as jest.Mock).mock.calls[0][0](response);
  expect(onTap).toHaveBeenCalledWith({ type: "MESSAGE" });
});

test("the note field stops at the length the API accepts", async () => {
  mockParams = undefined;
  await render(
    <PrototypeProvider>
      <CreateActivityScreen />
    </PrototypeProvider>,
  );
  expect(screen.getByLabelText("A note for your campus buddy").props.maxLength).toBe(300);
});

test("limits are explained", () => {
  expect(toActivityApiError(httpError(429))).toEqual(expect.objectContaining<Partial<ActivityApiError>>({ code: "RATE_LIMITED" }));
  expect(authErrorMessage(new AuthError("CODE_RATE_LIMITED", { retryAfterSeconds: 1500 }))).toContain("Wait 25 minutes");
  expect(authErrorMessage(new AuthError("CODE_RATE_LIMITED", { retryAfterSeconds: 40 }))).toContain("Wait 40 seconds");
});
