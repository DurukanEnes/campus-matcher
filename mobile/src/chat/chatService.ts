import { isAxiosError, type AxiosInstance } from "axios";
import { apiClient, currentAccessToken, renewSession } from "../api/client";
import { MAX_MESSAGE_LENGTH, validateMessage } from "./chatRules";

// WBS-6.2b: the chat screen connected to the chat service of WBS-6.1.
// The contract is in app/chat/schemas.py:
// - GET /chats/{id} says whether the member can write;
// - GET /chats/{id}/messages?after_id= gives the history and the catch-up after a reconnect;
// - WS /ws/chats/{id}: the first frame is {type: "auth", token}, then {type: "message",
//   client_message_id, content} frames. The server acks each message and pushes the
//   partner's messages. A message is kept until its ack and resent with the same
//   client_message_id after a reconnect; the server stores it only once.
// - When a cancel, a decline, a block, or a deletion changes the chat, the server tells the open
//   sockets at once: {type: "chat_read_only"}, or it closes them (CLOSE_CHAT_NOT_FOUND, CLOSE_FORBIDDEN).

// ---- API bodies -------------------------------------------------------------

/** `MessageOut` in app/chat/schemas.py. */
export type MessageBody = {
  id: number;
  chat_id: number;
  sender_id: number;
  content: string;
  client_message_id: string | null;
  created_at: string;
};

/** `ChatStatusOut` in app/chat/schemas.py. */
export type ChatStatusBody = { chat_id: number; can_write: boolean; reason_code: "READ_ONLY" | null };

type ServerFrame =
  | { type: "auth_ok" }
  | { type: "ack"; duplicate: boolean; message: MessageBody }
  | { type: "message"; message: MessageBody }
  | { type: "activity_ended" }
  | { type: "chat_read_only" }
  | { type: "error"; code: string; message: string };

/** WebSocket close codes of app/chat/schemas.py. */
export const CLOSE_UNAUTHENTICATED = 4401;
export const CLOSE_FORBIDDEN = 4403;
export const CLOSE_CHAT_NOT_FOUND = 4404;
export const CLOSE_ACTIVITY_ENDED = 4410;

/** The part of a WebSocket the chat uses, so tests can play the server. */
export type ChatSocket = {
  send(data: string): void;
  close(code?: number): void;
  onopen: (() => void) | null;
  onmessage: ((event: { data: string }) => void) | null;
  onclose: ((event: { code: number }) => void) | null;
  onerror: (() => void) | null;
};

// ---- Errors -----------------------------------------------------------------

/**
 * ended: the chat is gone (the activity was deleted at 23:59).
 * unavailable: the member may not read it (a block or a suspension, never said which, FR-20).
 */
export type ChatErrorCode = "ended" | "unavailable" | "SESSION_EXPIRED" | "NETWORK" | "UNKNOWN";

const errorCopy: Record<ChatErrorCode, string> = {
  ended: "This activity has ended.",
  unavailable: "This chat is no longer available.",
  SESSION_EXPIRED: "Your session has ended. Sign in again.",
  NETWORK: "Can’t reach CampusMatcher. Check your connection and try again.",
  UNKNOWN: "Something went wrong. Try again.",
};

export class ChatError extends Error {
  readonly code: ChatErrorCode;

  constructor(code: ChatErrorCode) {
    super(errorCopy[code]);
    this.name = "ChatError";
    this.code = code;
  }
}

export function toChatError(error: unknown): ChatError {
  if (error instanceof ChatError) return error;
  if (!isAxiosError(error)) return new ChatError("UNKNOWN");
  if (!error.response) return new ChatError("NETWORK");
  switch (error.response.status) {
    case 401:
      return new ChatError("SESSION_EXPIRED");
    case 403:
      return new ChatError("unavailable");
    case 404:
      return new ChatError("ended");
    default:
      return new ChatError("UNKNOWN");
  }
}

// ---- Service ----------------------------------------------------------------

export type ChatService = {
  getStatus(chatId: number): Promise<ChatStatusBody>;
  /** Messages with an id above `afterId`, oldest first (one page of at most PAGE_SIZE). */
  getMessages(chatId: number, afterId: number): Promise<MessageBody[]>;
  openSocket(chatId: number): ChatSocket;
  /** The access token for the socket's first frame. */
  accessToken(): string | undefined;
  /** After the socket refused `refusedToken`: a new token, or undefined when the session ended. */
  renewSession?(refusedToken: string): Promise<string | undefined>;
};

/** The largest page the history endpoint allows. */
export const PAGE_SIZE = 200;

export function chatSocketUrl(baseUrl: string, chatId: number): string {
  return `${baseUrl.replace(/\/+$/, "").replace(/^http/, "ws")}/ws/chats/${chatId}`;
}

async function call<T>(request: () => Promise<{ data: T }>): Promise<T> {
  try {
    return (await request()).data;
  } catch (error) {
    throw toChatError(error);
  }
}

export function createChatService(client: Pick<AxiosInstance, "get"> = apiClient): ChatService {
  return {
    getStatus(chatId) {
      return call(() => client.get<ChatStatusBody>(`/chats/${chatId}`));
    },
    getMessages(chatId, afterId) {
      return call(() =>
        client.get<MessageBody[]>(`/chats/${chatId}/messages`, { params: { after_id: afterId, limit: PAGE_SIZE } }),
      );
    },
    openSocket(chatId) {
      return new WebSocket(chatSocketUrl(apiClient.defaults.baseURL ?? "", chatId)) as unknown as ChatSocket;
    },
    accessToken: currentAccessToken,
    renewSession,
  };
}

// ---- Connection -------------------------------------------------------------

export type ChatEntry = {
  /** Stable key for the list: the message id, or the client id while it waits for its ack. */
  key: string;
  id?: number;
  text: string;
  mine: boolean;
  /** ISO time from the server; missing while the message waits for its ack. */
  createdAt?: string;
  pending: boolean;
};

/**
 * loading: the history is read. connecting / reconnecting: the socket is opening.
 * live: messages can be sent. ended / unavailable: final (see ChatErrorCode).
 * error: the history could not be read; `retry` tries again.
 * In a chat that became read-only, `error` names the messages that could not be sent.
 */
export type ChatStatus = "loading" | "connecting" | "live" | "reconnecting" | "ended" | "unavailable" | "error";

export type ChatView = { status: ChatStatus; canWrite: boolean; messages: ChatEntry[]; error: string | null };

/** Waits before each reconnect; the last delay repeats. */
export const RECONNECT_DELAYS_MS = [1000, 2000, 5000, 10000];

type Schedule = (run: () => void, ms: number) => () => void;

const defaultSchedule: Schedule = (run, ms) => {
  const timer = setTimeout(run, ms);
  return () => clearTimeout(timer);
};

let clientCounter = 0;

function newClientMessageId(): string {
  clientCounter += 1;
  return `${Date.now().toString(36)}-${clientCounter}-${Math.random().toString(36).slice(2, 10)}`;
}

type Pending = { clientId: string; text: string };

/**
 * One open chat: its history, its socket, and the messages that wait for an ack.
 * Every change is reported through `onChange`; the screen only renders it.
 */
export class ChatConnection {
  private readonly chatId: number;
  private readonly meId: number;
  private readonly service: ChatService;
  private readonly onChange: (view: ChatView) => void;
  private readonly schedule: Schedule;
  private readonly delays: number[];

  private status: ChatStatus = "loading";
  private canWrite = false;
  private error: string | null = null;
  private readonly messages = new Map<number, MessageBody>();
  private pending: Pending[] = [];
  /** Messages the read-only chat did not take; the member is told about them. */
  private unsent: Pending[] = [];
  private socket: ChatSocket | null = null;
  private cancelRetry: (() => void) | null = null;
  private attempt = 0;
  private stopped = false;
  /** The app is in the background: no socket, so the server sends push notifications instead. */
  private paused = false;
  /** The token sent in the open socket's first frame. */
  private sentToken: string | undefined;

  constructor(options: {
    chatId: number;
    meId: number;
    service: ChatService;
    onChange: (view: ChatView) => void;
    schedule?: Schedule;
    reconnectDelaysMs?: number[];
  }) {
    this.chatId = options.chatId;
    this.meId = options.meId;
    this.service = options.service;
    this.onChange = options.onChange;
    this.schedule = options.schedule ?? defaultSchedule;
    this.delays = options.reconnectDelaysMs ?? RECONNECT_DELAYS_MS;
  }

  start(): void {
    this.stopped = false;
    this.update({ status: "loading", error: null });
    void this.load();
  }

  /** After a failed first load. */
  retry(): void {
    if (this.status === "error") this.start();
  }

  stop(): void {
    this.stopped = true;
    this.cancelRetry?.();
    this.cancelRetry = null;
    const socket = this.socket;
    this.socket = null;
    socket?.close(1000);
  }

  /**
   * The app went to the background. While the socket is open the server takes the member as
   * online and sends no push notification (FR-18), so it is closed until `resume`.
   */
  pause(): void {
    if (this.paused || this.stopped) return;
    this.paused = true;
    this.cancelRetry?.();
    this.cancelRetry = null;
    const socket = this.socket;
    this.socket = null;
    if (!socket) return;
    this.update({ status: "reconnecting" });
    socket.close(1000);
  }

  /** The app is back: connects again, sends what waited, and reads the missed messages. */
  resume(): void {
    if (!this.paused) return;
    this.paused = false;
    if (this.stopped || this.socket) return;
    if (this.status === "connecting" || this.status === "reconnecting") {
      this.attempt = 0;
      this.connect("reconnecting");
    }
  }

  /** Sends a message; returns why it was refused, or undefined when it was sent. */
  send(text: string): string | undefined {
    const content = text.trim();
    if (!content) return "Write a message first.";
    const problem = validateMessage(content);
    if (problem) return problem;
    if (!this.canWrite || this.isFinal()) return "You can’t send messages in this chat anymore.";
    const pending = { clientId: newClientMessageId(), text: content.slice(0, MAX_MESSAGE_LENGTH) };
    this.pending = [...this.pending, pending];
    // Without a live socket it waits; it is sent once the socket is open again.
    if (this.status === "live") this.sendFrame(pending);
    this.emit();
    return undefined;
  }

  private async load(): Promise<void> {
    try {
      const [status] = await Promise.all([this.service.getStatus(this.chatId), this.catchUp()]);
      if (this.stopped) return;
      this.canWrite = status.can_write;
      this.connect("connecting");
    } catch (reason) {
      if (this.stopped) return;
      const error = toChatError(reason);
      if (error.code === "ended" || error.code === "unavailable") this.update({ status: error.code, error: null });
      else this.update({ status: "error", error: error.message });
    }
  }

  /** Reads every message after the last one known. */
  private async catchUp(): Promise<void> {
    for (;;) {
      const page = await this.service.getMessages(this.chatId, this.lastId());
      if (this.stopped) return;
      page.forEach((item) => this.store(item));
      this.emit();
      if (page.length < PAGE_SIZE) return;
    }
  }

  private connect(status: "connecting" | "reconnecting"): void {
    this.update({ status });
    if (this.paused) return; // `resume` connects
    const socket = this.service.openSocket(this.chatId);
    this.socket = socket;
    socket.onopen = () => {
      if (this.socket !== socket) return;
      this.sentToken = this.service.accessToken();
      socket.send(JSON.stringify({ type: "auth", token: this.sentToken ?? "" }));
    };
    socket.onmessage = (event) => {
      if (this.socket === socket) this.receive(event.data);
    };
    socket.onclose = (event) => {
      if (this.socket === socket) this.closed(event.code);
    };
    socket.onerror = () => {
      // React Native reports the reason in onclose, which follows.
    };
  }

  private receive(data: string): void {
    let frame: ServerFrame;
    try {
      frame = JSON.parse(data) as ServerFrame;
    } catch {
      return;
    }
    switch (frame.type) {
      case "auth_ok":
        this.attempt = 0;
        this.update({ status: "live", error: null });
        this.pending.forEach((item) => this.sendFrame(item));
        // Messages that arrived while the socket was closed.
        this.catchUp().catch(() => undefined);
        return;
      case "ack":
      case "message":
        this.store(frame.message);
        this.emit();
        return;
      case "activity_ended":
        this.finish("ended");
        return;
      case "chat_read_only":
        this.readOnly();
        return;
      case "error":
        if (frame.code === "CHAT_READ_ONLY") this.readOnly();
        return;
    }
  }

  private closed(code: number): void {
    this.socket = null;
    if (this.stopped || this.isFinal()) return;
    if (code === CLOSE_ACTIVITY_ENDED || code === CLOSE_CHAT_NOT_FOUND) return this.finish("ended");
    if (code === CLOSE_FORBIDDEN) return this.finish("unavailable");
    // A lost connection, or a refused access token (CLOSE_UNAUTHENTICATED): the session is
    // refreshed first, and the next try sends the new token. A session the server has ended
    // signs the member out, which closes this screen.
    this.update({ status: "reconnecting" });
    const refused = code === CLOSE_UNAUTHENTICATED ? this.sentToken : undefined;
    if (refused && this.service.renewSession) {
      this.service
        .renewSession(refused)
        .catch(() => undefined)
        .then(() => this.scheduleReconnect());
      return;
    }
    this.scheduleReconnect();
  }

  private scheduleReconnect(): void {
    if (this.stopped || this.paused || this.isFinal() || this.socket || this.cancelRetry) return;
    const delay = this.delays[Math.min(this.attempt, this.delays.length - 1)];
    this.attempt += 1;
    this.cancelRetry = this.schedule(() => {
      this.cancelRetry = null;
      if (!this.stopped) this.connect("reconnecting");
    }, delay);
  }

  /** The chat became read-only: messages that wait for an ack can no longer be sent. */
  private readOnly(): void {
    this.canWrite = false;
    this.unsent = [...this.unsent, ...this.pending];
    this.pending = [];
    this.emit();
  }

  private finish(status: "ended" | "unavailable"): void {
    this.cancelRetry?.();
    this.cancelRetry = null;
    const socket = this.socket;
    this.socket = null;
    socket?.close(1000);
    this.pending = [];
    this.canWrite = false;
    this.update({ status, error: null });
  }

  private sendFrame(item: Pending): void {
    this.socket?.send(JSON.stringify({ type: "message", client_message_id: item.clientId, content: item.text }));
  }

  private store(message: MessageBody): void {
    this.messages.set(message.id, message);
    if (message.client_message_id) {
      const others = (item: Pending) => item.clientId !== message.client_message_id;
      this.pending = this.pending.filter(others);
      this.unsent = this.unsent.filter(others); // stored after all; only its ack was lost
    }
  }

  private lastId(): number {
    let last = 0;
    this.messages.forEach((_message, id) => {
      if (id > last) last = id;
    });
    return last;
  }

  private isFinal(): boolean {
    return this.status === "ended" || this.status === "unavailable";
  }

  private update(changes: { status?: ChatStatus; error?: string | null }): void {
    if (changes.status !== undefined) this.status = changes.status;
    if (changes.error !== undefined) this.error = changes.error;
    this.emit();
  }

  private emit(): void {
    const stored = [...this.messages.values()]
      .sort((a, b) => a.id - b.id)
      .map<ChatEntry>((item) => ({
        key: String(item.id),
        id: item.id,
        text: item.content,
        mine: item.sender_id === this.meId,
        createdAt: item.created_at,
        pending: false,
      }));
    const waiting = this.pending.map<ChatEntry>((item) => ({
      key: item.clientId,
      text: item.text,
      mine: true,
      pending: true,
    }));
    const notSent = this.unsent.length > 0 ? `Not sent: ${this.unsent.map((item) => `“${item.text}”`).join(", ")}` : null;
    this.onChange({
      status: this.status,
      canWrite: this.canWrite,
      messages: [...stored, ...waiting],
      error: this.error ?? notSent,
    });
  }
}
