import { act, fireEvent, render, screen } from "@testing-library/react-native";
import { AxiosError, type AxiosResponse, type InternalAxiosRequestConfig } from "axios";
import { ChatApiProvider } from "../../../mobile/src/chat/ChatContext";
import {
  ChatConnection,
  chatSocketUrl,
  createChatService,
  toChatError,
  type ChatService,
  type ChatSocket,
  type ChatView,
  type MessageBody,
} from "../../../mobile/src/chat/chatService";
import { MAX_MESSAGE_LENGTH } from "../../../mobile/src/chat/chatRules";
import { JoinActivityProvider } from "../../../mobile/src/joinActivity/JoinActivityContext";
import type {
  IncomingJoinRequestBody,
  JoinActivityService,
  JoinRequestBody,
} from "../../../mobile/src/joinActivity/joinActivityService";
import { routeForNotification } from "../../../mobile/src/notifications/routing";
import { PrototypeProvider } from "../../../mobile/src/prototype/PrototypeData";
import ChatScreen from "../../../mobile/src/screens/ChatScreen";

// WBS-6.2b: the chat screen connected to the chat service of WBS-6.1
// (GET /chats/{id}, GET /chats/{id}/messages, WS /ws/chats/{id}; see app/chat/schemas.py).

const mockNavigate = jest.fn();
let mockParams: { requestId: string; chatId?: string } = { requestId: "100" };

jest.mock("@react-navigation/native", () => ({
  useNavigation: () => ({ navigate: mockNavigate, goBack: jest.fn() }),
  useRoute: () => ({ params: mockParams }),
}));

beforeEach(() => {
  mockNavigate.mockClear();
  mockParams = { requestId: "100" };
});

const ME = 2;
const PARTNER = 1;

function message(id: number, senderId: number, content: string, clientId: string | null = null): MessageBody {
  return {
    id,
    chat_id: 7,
    sender_id: senderId,
    content,
    client_message_id: clientId,
    created_at: `2026-12-12T${String(9 + id).padStart(2, "0")}:00:00Z`,
  };
}

/** A WebSocket stand-in: the test plays the server. */
class FakeSocket implements ChatSocket {
  sent: Record<string, unknown>[] = [];
  closedWith: number | undefined;
  onopen: (() => void) | null = null;
  onmessage: ((event: { data: string }) => void) | null = null;
  onclose: ((event: { code: number }) => void) | null = null;
  onerror: (() => void) | null = null;

  send(data: string) {
    this.sent.push(JSON.parse(data));
  }
  close(code?: number) {
    this.closedWith = code ?? 1000;
  }
  // Server side
  open() {
    this.onopen?.();
  }
  push(frame: Record<string, unknown>) {
    this.onmessage?.({ data: JSON.stringify(frame) });
  }
  drop(code: number) {
    this.onclose?.({ code });
  }
  frames(type: string) {
    return this.sent.filter((frame) => frame.type === type);
  }
}

function fakeChatService(history: MessageBody[] = [], canWrite = true) {
  const sockets: FakeSocket[] = [];
  const stored = [...history];
  const service: jest.Mocked<ChatService> = {
    getStatus: jest.fn(async (chatId) => ({ chat_id: chatId, can_write: canWrite, reason_code: canWrite ? null : "READ_ONLY" })),
    getMessages: jest.fn(async (_chatId, afterId) => stored.filter((item) => item.id > afterId)),
    openSocket: jest.fn(() => {
      const socket = new FakeSocket();
      sockets.push(socket);
      return socket;
    }),
    accessToken: jest.fn(() => "access-token"),
  };
  return { service, sockets, stored, latest: () => sockets[sockets.length - 1] };
}

/** Runs the scheduled reconnects by hand. */
function manualTimers() {
  const pending: { run: () => void; ms: number }[] = [];
  return {
    schedule: (run: () => void, ms: number) => {
      const entry = { run, ms };
      pending.push(entry);
      return () => pending.splice(pending.indexOf(entry), 1);
    },
    pending,
    runNext() {
      pending.shift()?.run();
    },
  };
}

const flush = () => act(async () => {});

function connection(fake: ReturnType<typeof fakeChatService>, timers = manualTimers()) {
  const views: ChatView[] = [];
  const chat = new ChatConnection({
    chatId: 7,
    meId: ME,
    service: fake.service,
    onChange: (view) => views.push(view),
    schedule: timers.schedule,
  });
  return { chat, view: () => views[views.length - 1], timers };
}

/** Starts the connection and lets the server accept it. */
async function connected(fake: ReturnType<typeof fakeChatService>) {
  const setup = connection(fake);
  setup.chat.start();
  await flush();
  fake.latest().open();
  fake.latest().push({ type: "auth_ok" });
  await flush();
  return setup;
}

// ---- Service ------------------------------------------------------------------

describe("chat service", () => {
  test("the socket address follows the API address, with WSS for HTTPS", () => {
    expect(chatSocketUrl("https://campus.example.com", 7)).toBe("wss://campus.example.com/ws/chats/7");
    expect(chatSocketUrl("http://localhost:8000/", 7)).toBe("ws://localhost:8000/ws/chats/7");
  });

  test("reads the chat status and the messages after the last one seen", async () => {
    const get = jest.fn(async (url: string) => ({ data: url.endsWith("/messages") ? [] : { chat_id: 7, can_write: true, reason_code: null } }));
    const service = createChatService({ get } as never);

    await service.getStatus(7);
    await service.getMessages(7, 12);

    expect(get).toHaveBeenCalledWith("/chats/7");
    expect(get).toHaveBeenCalledWith("/chats/7/messages", { params: { after_id: 12, limit: 200 } });
  });

  test("maps API errors to chat errors", () => {
    const response = (status: number) =>
      new AxiosError("failed", undefined, undefined, undefined, {
        status,
        data: {},
        statusText: "",
        headers: {},
        config: {} as InternalAxiosRequestConfig,
      } as AxiosResponse);

    expect(toChatError(response(404)).code).toBe("ended");
    expect(toChatError(response(403)).code).toBe("unavailable");
    expect(toChatError(response(401)).code).toBe("SESSION_EXPIRED");
    expect(toChatError(new AxiosError("offline")).code).toBe("NETWORK");
  });
});

// ---- Connection -----------------------------------------------------------------

describe("chat connection", () => {
  test("loads the history, then authenticates with the first frame", async () => {
    const fake = fakeChatService([message(1, PARTNER, "Hi! Can I join?"), message(2, ME, "Sure")]);
    const { chat, view } = connection(fake);

    chat.start();
    await flush();
    expect(view().status).toBe("connecting");
    expect(view().messages.map((item) => [item.text, item.mine])).toEqual([
      ["Hi! Can I join?", false],
      ["Sure", true],
    ]);

    fake.latest().open();
    expect(fake.latest().sent[0]).toEqual({ type: "auth", token: "access-token" });
    fake.latest().push({ type: "auth_ok" });
    await flush();
    expect(view().status).toBe("live");
  });

  test("a sent message waits for its ack", async () => {
    const fake = fakeChatService();
    const { chat, view } = await connected(fake);

    expect(chat.send("  Second floor  ")).toBeUndefined();
    const frame = fake.latest().frames("message")[0] as { client_message_id: string; content: string };
    expect(frame.content).toBe("Second floor");
    expect(frame.client_message_id).toEqual(expect.any(String));
    expect(view().messages).toEqual([expect.objectContaining({ text: "Second floor", mine: true, pending: true })]);

    fake.latest().push({ type: "ack", duplicate: false, message: message(5, ME, "Second floor", frame.client_message_id) });
    expect(view().messages).toEqual([expect.objectContaining({ id: 5, text: "Second floor", pending: false })]);
  });

  test("refuses an empty or too long message", async () => {
    const fake = fakeChatService();
    const { chat } = await connected(fake);

    expect(chat.send("   ")).toBeDefined();
    expect(chat.send("a".repeat(MAX_MESSAGE_LENGTH + 1))).toBe(`A message can have at most ${MAX_MESSAGE_LENGTH} characters.`);
    expect(fake.latest().frames("message")).toHaveLength(0);
  });

  test("shows the partner's messages once", async () => {
    const fake = fakeChatService([message(1, PARTNER, "Hi!")]);
    const { view } = await connected(fake);

    fake.latest().push({ type: "message", message: message(2, PARTNER, "Near the stairs?") });
    fake.latest().push({ type: "message", message: message(2, PARTNER, "Near the stairs?") });

    expect(view().messages.map((item) => item.text)).toEqual(["Hi!", "Near the stairs?"]);
  });

  test("reconnects after a lost connection, resends what was not acknowledged, and catches up", async () => {
    const fake = fakeChatService([message(1, PARTNER, "Hi!")]);
    const { chat, view, timers } = await connected(fake);
    chat.send("On my way");
    const first = fake.latest();
    const clientId = (first.frames("message")[0] as { client_message_id: string }).client_message_id;

    first.drop(1006);
    expect(view().status).toBe("reconnecting");
    expect(timers.pending).toHaveLength(1);

    fake.stored.push(message(2, PARTNER, "Sent while you were away"));
    timers.runNext();
    const second = fake.latest();
    expect(second).not.toBe(first);
    second.open();
    second.push({ type: "auth_ok" });
    await flush();

    expect(view().status).toBe("live");
    expect(second.frames("message")).toEqual([{ type: "message", client_message_id: clientId, content: "On my way" }]);
    expect(fake.service.getMessages).toHaveBeenLastCalledWith(7, 1);
    expect(view().messages.map((item) => item.text)).toEqual(["Hi!", "Sent while you were away", "On my way"]);
  });

  test("a message stored before the connection was lost is not shown twice", async () => {
    const fake = fakeChatService();
    const { chat, view, timers } = await connected(fake);
    chat.send("Hello");
    const clientId = (fake.latest().frames("message")[0] as { client_message_id: string }).client_message_id;

    fake.latest().drop(1006);
    fake.stored.push(message(3, ME, "Hello", clientId));
    timers.runNext();
    fake.latest().open();
    fake.latest().push({ type: "auth_ok" });
    await flush();

    expect(view().messages).toEqual([expect.objectContaining({ id: 3, text: "Hello", pending: false })]);
  });

  test("the end of the activity closes the chat for good", async () => {
    const fake = fakeChatService();
    const { view, timers } = await connected(fake);

    fake.latest().push({ type: "activity_ended" });
    fake.latest().drop(4410);

    expect(view().status).toBe("ended");
    expect(timers.pending).toHaveLength(0);
  });

  test("a deleted chat counts as ended and a chat without access as unavailable", async () => {
    const deleted = fakeChatService();
    const a = await connected(deleted);
    deleted.latest().drop(4404);
    expect(a.view().status).toBe("ended");

    const blocked = fakeChatService();
    const b = await connected(blocked);
    blocked.latest().drop(4403);
    expect(b.view().status).toBe("unavailable");
    expect(b.timers.pending).toHaveLength(0);
  });

  test("a read-only chat keeps its history but takes no messages", async () => {
    const fake = fakeChatService([message(1, PARTNER, "Hi!")], false);
    const { chat, view } = await connected(fake);

    expect(view().canWrite).toBe(false);
    expect(chat.send("Hello?")).toBeDefined();
    expect(fake.latest().frames("message")).toHaveLength(0);
  });

  test("becomes read-only when the server refuses a message", async () => {
    const fake = fakeChatService();
    const { chat, view } = await connected(fake);
    chat.send("Hello");

    fake.latest().push({ type: "error", code: "CHAT_READ_ONLY", message: "This chat is read-only; you cannot send messages." });

    expect(view().canWrite).toBe(false);
    expect(view().messages).toEqual([]);
  });

  test("becomes read-only at once when the server says so (a cancel or a decline)", async () => {
    const fake = fakeChatService([message(1, PARTNER, "Hi!")]);
    const { chat, view } = await connected(fake);
    chat.send("Still on?");

    fake.latest().push({ type: "chat_read_only" });

    expect(view().status).toBe("live");
    expect(view().canWrite).toBe(false);
    expect(view().messages.map((item) => item.text)).toEqual(["Hi!"]);
    expect(chat.send("Hello")).toBe("You can’t send messages in this chat anymore.");
  });

  test("a refused token renews the session before the next try", async () => {
    const fake = fakeChatService();
    let release: (token: string | undefined) => void = () => undefined;
    fake.service.renewSession = jest.fn(() => new Promise<string | undefined>((resolve) => (release = resolve)));
    const { timers, view } = await connected(fake);

    fake.latest().drop(4401);
    expect(fake.service.renewSession).toHaveBeenCalledWith("access-token");
    expect(view().status).toBe("reconnecting");
    expect(timers.pending).toHaveLength(0); // waits for the new token

    fake.service.accessToken.mockReturnValue("access-token-2");
    release("access-token-2");
    await flush();
    timers.runNext();
    fake.latest().open();
    expect(fake.latest().sent[0]).toEqual({ type: "auth", token: "access-token-2" });
  });

  test("a lost connection reconnects without renewing the session", async () => {
    const fake = fakeChatService();
    fake.service.renewSession = jest.fn(async () => "new");
    const { timers } = await connected(fake);

    fake.latest().drop(1006);

    expect(fake.service.renewSession).not.toHaveBeenCalled();
    expect(timers.pending).toHaveLength(1);
  });

  test("leaving the screen while the session is renewed does not reconnect", async () => {
    const fake = fakeChatService();
    let release: (token: string | undefined) => void = () => undefined;
    fake.service.renewSession = jest.fn(() => new Promise<string | undefined>((resolve) => (release = resolve)));
    const { chat, timers } = await connected(fake);

    fake.latest().drop(4401);
    chat.stop();
    release(undefined);
    await flush();

    expect(timers.pending).toHaveLength(0);
  });

  test("a chat that no longer exists ends before connecting", async () => {
    const fake = fakeChatService();
    fake.service.getStatus.mockRejectedValueOnce(toChatError(notFound()));
    const { chat, view } = connection(fake);

    chat.start();
    await flush();

    expect(view().status).toBe("ended");
    expect(fake.service.openSocket).not.toHaveBeenCalled();
  });

  test("a failed first load can be tried again", async () => {
    const fake = fakeChatService([message(1, PARTNER, "Hi!")]);
    fake.service.getMessages.mockRejectedValueOnce(new AxiosError("offline"));
    const { chat, view } = connection(fake);

    chat.start();
    await flush();
    expect(view().status).toBe("error");
    expect(view().error).toBe("Can’t reach CampusMatcher. Check your connection and try again.");

    chat.retry();
    await flush();
    expect(view().status).toBe("connecting");
    expect(view().messages).toHaveLength(1);
  });

  test("leaving the screen closes the socket and stops reconnecting", async () => {
    const fake = fakeChatService();
    const { chat, timers } = await connected(fake);
    const socket = fake.latest();

    chat.stop();
    socket.drop(1000);

    expect(socket.closedWith).toBe(1000);
    expect(timers.pending).toHaveLength(0);
  });
});

function notFound() {
  return new AxiosError("not found", undefined, undefined, undefined, {
    status: 404,
    data: { detail: { code: "CHAT_NOT_FOUND" } },
    statusText: "",
    headers: {},
    config: {} as InternalAxiosRequestConfig,
  } as AxiosResponse);
}

// ---- Screen ----------------------------------------------------------------------

const ADA = { id: PARTNER, name: "Ada Demir", department: "Computer Engineering" };
const ME_MEMBER = { id: ME, name: "Ece Yılmaz", department: "Architecture" };

function sentRequest(status: JoinRequestBody["status"] = "PENDING", chatId: number | null = 7): JoinRequestBody {
  return {
    id: 100,
    activity_id: 11,
    requester_id: ME,
    request_message: "Hi! Can I join?",
    status,
    created_at: "2026-12-12T09:00:00Z",
    responded_at: null,
    chat_id: chatId,
    activity: {
      id: 11,
      owner_id: ADA.id,
      owner_name: ADA.name,
      category: "Gym",
      venue: "Ayazağa Campus Gym",
      planned_date: "2026-12-12",
      start_time: "18:30:00",
      end_time: "19:30:00",
    },
  };
}

function joinService(sent: JoinRequestBody[]): JoinActivityService {
  return {
    getFeed: jest.fn(async () => ({ items: [], nextCursor: null, hasMore: false })),
    getMember: jest.fn(async () => ({ name: ADA.name, department: ADA.department })),
    getMyActivities: jest.fn(async () => []),
    // Used by the inbox once PR #53 is merged (FR-20).
    getBlockedMemberIds: jest.fn(async () => []),
    getIncomingRequests: jest.fn(async (): Promise<IncomingJoinRequestBody[]> => []),
    getSentRequests: jest.fn(async () => sent),
    sendJoinRequest: jest.fn(),
    acceptRequest: jest.fn(),
    rejectRequest: jest.fn(),
  } as unknown as JoinActivityService;
}

function apiTree(chat: ChatService, sent: JoinRequestBody[] = [sentRequest()]) {
  return (
    <PrototypeProvider>
      <JoinActivityProvider service={joinService(sent)} me={ME_MEMBER} today={() => new Date(2026, 11, 12, 10, 0)}>
        <ChatApiProvider value={{ service: chat, meId: ME }}>
          <ChatScreen />
        </ChatApiProvider>
      </JoinActivityProvider>
    </PrototypeProvider>
  );
}

async function openChat(fake: ReturnType<typeof fakeChatService>, sent?: JoinRequestBody[]) {
  await render(apiTree(fake.service, sent));
  await flush();
  if (fake.sockets.length > 0) {
    await act(async () => {
      fake.latest().open();
      fake.latest().push({ type: "auth_ok" });
    });
  }
}

describe("chat screen with the API", () => {
  test("shows the stored messages of the request's chat", async () => {
    const fake = fakeChatService([message(1, ME, "Hi! Can I join?"), message(2, PARTNER, "Sure, see you there")]);
    await openChat(fake);

    expect(fake.service.getMessages).toHaveBeenCalledWith(7, 0);
    expect(screen.getByText("Ada Demir")).toBeTruthy();
    expect(screen.getByText("PENDING")).toBeTruthy();
    expect(screen.getByLabelText("You: Hi! Can I join?")).toBeTruthy();
    expect(screen.getByLabelText("Ada Demir: Sure, see you there")).toBeTruthy();
  });

  test("a sent message goes through the socket", async () => {
    const fake = fakeChatService([message(1, ME, "Hi! Can I join?")]);
    await openChat(fake);

    await fireEvent.changeText(screen.getByLabelText("Chat message"), "Second floor");
    await fireEvent.press(screen.getByRole("button", { name: "Send message" }));

    expect(fake.latest().frames("message")).toEqual([
      expect.objectContaining({ type: "message", content: "Second floor" }),
    ]);
    expect(screen.getByLabelText("You: Second floor")).toBeTruthy();
    expect(screen.getByText("Sending…")).toBeTruthy();
    expect(screen.getByLabelText("Chat message").props.value).toBe("");
  });

  test("a chat made read-only while open reads the request again to say why", async () => {
    const fake = fakeChatService([message(1, ME, "Hi! Can I join?")]);
    const sent = [sentRequest("ACCEPTED")];
    await openChat(fake, sent);
    expect(screen.getByLabelText("Chat message")).toBeTruthy();

    sent[0] = { ...sent[0], status: "CANCELLED" };
    await act(async () => fake.latest().push({ type: "chat_read_only" }));
    await flush();

    expect(screen.getByText("This match was cancelled. The chat is read-only.")).toBeTruthy();
    expect(screen.queryByLabelText("Chat message")).toBeNull();
  });

  test("the chat id of a notification is used before the requests are loaded", async () => {
    mockParams = { requestId: "100", chatId: "9" };
    const fake = fakeChatService();
    await openChat(fake);

    expect(fake.service.getStatus).toHaveBeenCalledWith(9);
  });

  test("shows the ended state when the activity is deleted at 23:59", async () => {
    const fake = fakeChatService([message(1, ME, "Hi! Can I join?")]);
    await openChat(fake);

    await act(async () => {
      fake.latest().push({ type: "activity_ended" });
      fake.latest().drop(4410);
    });

    expect(screen.getByText("This activity has ended")).toBeTruthy();
    expect(screen.queryByLabelText("Chat message")).toBeNull();
  });

  test("a request that is gone shows the ended state", async () => {
    const fake = fakeChatService();
    await openChat(fake, []);

    expect(screen.getByText("This activity has ended")).toBeTruthy();
    expect(fake.service.openSocket).not.toHaveBeenCalled();
  });

  test("a cancelled match is read-only", async () => {
    const fake = fakeChatService([message(1, ME, "Hi! Can I join?")], false);
    await openChat(fake, [sentRequest("CANCELLED")]);

    expect(screen.getByText("This match was cancelled. The chat is read-only.")).toBeTruthy();
    expect(screen.queryByLabelText("Chat message")).toBeNull();
  });

  test("a chat the server made read-only says so", async () => {
    const fake = fakeChatService([message(1, ME, "Hi! Can I join?")], false);
    await openChat(fake);

    expect(screen.getByText("You can’t send messages in this chat anymore.")).toBeTruthy();
  });

  test("tells the member while it reconnects", async () => {
    const fake = fakeChatService([message(1, ME, "Hi! Can I join?")]);
    await openChat(fake);

    await act(async () => fake.latest().drop(1006));

    expect(screen.getByText("Reconnecting…")).toBeTruthy();
  });
});

// ---- Notifications -------------------------------------------------------------------

test("a message notification opens its chat directly", () => {
  expect(routeForNotification({ type: "MESSAGE", request_id: "100", chat_id: "7" })).toEqual({
    name: "Chat",
    params: { requestId: "100", chatId: "7" },
  });
  expect(routeForNotification({ type: "MESSAGE", request_id: "100" })).toEqual({
    name: "Chat",
    params: { requestId: "100" },
  });
});
