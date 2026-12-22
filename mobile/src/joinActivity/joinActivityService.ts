import { isAxiosError, type AxiosInstance } from "axios";
import { apiClient } from "../api/client";
import type { Activity, ActivityCategory, JoinRequest, RequestStatus, SendRequestResult } from "../prototype/PrototypeData";

// WBS-5.3b: the Join Activity feed, post detail, join requests, and the owner's
// request inbox, connected to the feed API (WBS-5.1), the post API, and the
// join request API (WBS-5.2). The access token is added by the shared client.

// ---- API bodies -------------------------------------------------------------

/** GET /activities item (`FeedItem` in app/routers/activities.py). */
export type FeedItemBody = {
  id: number;
  owner_id: number;
  owner_name?: string | null;
  category: string;
  venue: string;
  planned_date: string;
  start_time: string;
  end_time: string;
  note: string | null;
};

export type FeedPageBody = { items: FeedItemBody[]; next_cursor: string | null; has_more: boolean };

/** The member's own post (`ActivityOut` in app/activities/schemas.py). */
export type OwnActivityBody = {
  id: number;
  category: string;
  venue: { id: number; name: string };
  planned_date: string;
  start_time: string;
  end_time: string;
  note: string | null;
  status: "OPEN" | "MATCHED" | "CLOSED";
};

/** The post a request is about (`RequestActivityDetails`), also after the post left the feed. */
export type RequestActivityBody = {
  id: number;
  owner_id: number;
  owner_name: string | null;
  category: string;
  venue: string;
  planned_date: string;
  start_time: string;
  end_time: string;
};

export type JoinRequestBody = {
  id: number;
  activity_id: number;
  requester_id: number;
  request_message: string;
  status: "PENDING" | "ACCEPTED" | "REJECTED" | "CANCELLED";
  created_at: string;
  responded_at: string | null;
  match_id?: number | null;
  chat_id?: number | null;
  activity?: RequestActivityBody;
};

export type IncomingJoinRequestBody = JoinRequestBody & {
  requester_profile: { full_name: string | null; faculty: string | null; department: string | null };
};

export type MemberProfileBody = {
  user_id: number;
  display_name: string | null;
  faculty: string | null;
  department: string | null;
};

// ---- Screen models ----------------------------------------------------------

export type MemberSummary = { name: string; department: string };

export type FeedQuery = { category?: ActivityCategory; from?: number; to?: number; cursor?: string };

export type FeedPage = { items: FeedItemBody[]; nextCursor: string | null; hasMore: boolean };

export type JoinActivityErrorCode =
  | SendRequestResult
  | "SESSION_EXPIRED"
  | "INVALID_REQUEST"
  | "REQUEST_NOT_PENDING"
  | "REQUESTER_NOT_ACTIVE"
  | "MATCH_NOT_ACTIVE"
  | "ACTIVITY_STARTED"
  | "RATE_LIMITED"
  | "NETWORK"
  | "UNKNOWN";

export class JoinActivityError extends Error {
  constructor(readonly code: JoinActivityErrorCode, message: string) {
    super(message);
    this.name = "JoinActivityError";
  }
}

export type JoinActivityService = {
  getFeed(query: FeedQuery): Promise<FeedPage>;
  getMember(memberId: number): Promise<MemberSummary>;
  getMyActivities(): Promise<OwnActivityBody[]>;
  /** Ids of the members this member has blocked. */
  getBlockedMemberIds(): Promise<number[]>;
  getIncomingRequests(activityId: number): Promise<IncomingJoinRequestBody[]>;
  /** The requests for all of the member's own posts, or null when the server has no such endpoint yet. */
  getInbox?(): Promise<IncomingJoinRequestBody[] | null>;
  /** The member's own requests with their current status, newest first. */
  getSentRequests(): Promise<JoinRequestBody[]>;
  sendJoinRequest(activityId: number, message: string): Promise<JoinRequestBody>;
  /** FR-26: deletes a pending request and its chat. */
  withdrawRequest(requestId: number): Promise<void>;
  /** FR-27: either member cancels a match before the plan starts; the post opens again. */
  cancelMatch(matchId: number): Promise<void>;
  acceptRequest(requestId: number): Promise<void>;
  rejectRequest(requestId: number): Promise<void>;
};

// ---- Mapping ----------------------------------------------------------------

const CATEGORIES: ActivityCategory[] = ["Library", "Gym", "Cafeteria"];
const WEEKDAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

/** Library, Gym, or Cafeteria; a category the app doesn’t know yet is shown as Library. */
export function toCategory(name: string): ActivityCategory {
  return CATEGORIES.find((category) => category.toLowerCase() === name.toLowerCase()) ?? "Library";
}

/** "Today", "Tomorrow", or "Wed 9 Dec" for an ISO date (YYYY-MM-DD). */
export function dateLabel(plannedDate: string, today: Date = new Date()): string {
  const [year, month, day] = plannedDate.split("-").map(Number);
  const planned = new Date(year, month - 1, day);
  const start = new Date(today.getFullYear(), today.getMonth(), today.getDate());
  const days = Math.round((planned.getTime() - start.getTime()) / 86_400_000);
  if (days === 0) return "Today";
  if (days === 1) return "Tomorrow";
  return `${WEEKDAYS[planned.getDay()]} ${day} ${MONTHS[month - 1]}`;
}

/** "18:30–19:30" from "18:30:00" and "19:30:00". */
export function timeLabel(start: string, end: string): string {
  return `${start.slice(0, 5)}–${end.slice(0, 5)}`;
}

function periodOf(start: string): Activity["period"] {
  const hour = Number(start.slice(0, 2));
  if (hour < 12) return "Morning";
  if (hour < 17) return "Afternoon";
  return "Evening";
}

export function initialsOf(name: string): string {
  const initials = name
    .trim()
    .split(/\s+/)
    .filter(Boolean)
    .map((part) => part[0])
    .join("")
    .slice(0, 2)
    .toLocaleUpperCase("tr");
  return initials || "İT";
}

export const UNKNOWN_MEMBER: MemberSummary = { name: "İTÜ member", department: "" };

export function fromFeedItem(item: FeedItemBody, host: MemberSummary = UNKNOWN_MEMBER, today?: Date): Activity {
  return {
    id: String(item.id),
    category: toCategory(item.category),
    venue: item.venue,
    date: dateLabel(item.planned_date, today),
    time: timeLabel(item.start_time, item.end_time),
    period: periodOf(item.start_time),
    note: item.note ?? "",
    hostId: String(item.owner_id),
    host: host.name,
    initials: initialsOf(host.name),
    status: "open",
  };
}

export function fromOwnActivity(body: OwnActivityBody, me: { id: string; name: string }, today?: Date): Activity {
  return {
    id: String(body.id),
    category: toCategory(body.category),
    venue: body.venue.name,
    date: dateLabel(body.planned_date, today),
    time: timeLabel(body.start_time, body.end_time),
    period: periodOf(body.start_time),
    note: body.note ?? "",
    hostId: me.id,
    host: "You",
    initials: initialsOf(me.name),
    status: body.status === "OPEN" ? "open" : "matched",
  };
}

const requestStatus: Record<JoinRequestBody["status"], RequestStatus> = {
  PENDING: "pending",
  ACCEPTED: "accepted",
  REJECTED: "declined",
  CANCELLED: "cancelled",
};

/** Start of the plan in local (İstanbul) time. */
export function startOf(plannedDate: string, startTime: string): Date {
  const [year, month, day] = plannedDate.split("-").map(Number);
  const [hour, minute] = startTime.split(":").map(Number);
  return new Date(year, month - 1, day, hour, minute);
}

/** The match and start time, for the cancel action. */
function matchDetails(body: JoinRequestBody): Pick<JoinRequest, "matchId" | "startsAt"> {
  return {
    ...(body.match_id != null ? { matchId: String(body.match_id) } : {}),
    ...(body.activity ? { startsAt: startOf(body.activity.planned_date, body.activity.start_time) } : {}),
  };
}

export function fromIncomingRequest(body: IncomingJoinRequestBody): JoinRequest {
  const name = body.requester_profile.full_name?.trim() || UNKNOWN_MEMBER.name;
  return {
    id: String(body.id),
    activityId: String(body.activity_id),
    requesterId: String(body.requester_id),
    requester: name,
    requesterDepartment: body.requester_profile.department || body.requester_profile.faculty || "",
    initials: initialsOf(name),
    message: body.request_message,
    status: requestStatus[body.status],
    direction: "incoming",
    ...matchDetails(body),
    ...(body.chat_id != null ? { chatId: String(body.chat_id) } : {}),
  };
}

export function fromSentRequest(body: JoinRequestBody, me: { name: string; department: string }): JoinRequest {
  return {
    id: String(body.id),
    activityId: String(body.activity_id),
    requesterId: String(body.requester_id),
    requester: "You",
    requesterDepartment: me.department,
    initials: initialsOf(me.name),
    message: body.request_message,
    status: requestStatus[body.status],
    direction: "outgoing",
    ...matchDetails(body),
    ...(body.chat_id != null ? { chatId: String(body.chat_id) } : {}),
  };
}

/** The post of a sent request; an accepted request means the post is matched. */
export function fromRequestActivity(
  body: RequestActivityBody,
  status: JoinRequestBody["status"],
  today?: Date,
): Activity {
  const host = { name: body.owner_name?.trim() || UNKNOWN_MEMBER.name, department: "" };
  return {
    ...fromFeedItem({ ...body, note: null }, host, today),
    status: status === "ACCEPTED" ? "matched" : "open",
  };
}

/** API query for the hour chips; the API uses the half-open range [from, to). */
export function feedQuery(filters: { category: "All" | ActivityCategory; hour: [number, number] | null }): FeedQuery {
  return {
    ...(filters.category !== "All" ? { category: filters.category } : {}),
    ...(filters.hour ? { from: filters.hour[0], to: filters.hour[1] } : {}),
  };
}

// ---- Errors -----------------------------------------------------------------

const errorCopy: Record<JoinActivityErrorCode, string> = {
  sent: "",
  "own-post": "This is your own plan.",
  duplicate: "You already asked to join this plan.",
  closed: "This plan is no longer open for requests.",
  blocked: "You can’t send requests to this member.",
  "not-found": "This plan has ended or was removed.",
  SESSION_EXPIRED: "Your session has ended. Sign in again.",
  INVALID_REQUEST: "Check your message and try again.",
  REQUEST_NOT_PENDING: "This request was already answered.",
  REQUESTER_NOT_ACTIVE: "This member’s account is no longer active.",
  MATCH_NOT_ACTIVE: "This match was already cancelled.",
  ACTIVITY_STARTED: "This plan has already started, so the match can’t be cancelled.",
  RATE_LIMITED: "Too many requests. Wait a moment and try again.",
  NETWORK: "Can’t reach CampusMatcher. Check your connection and try again.",
  UNKNOWN: "Something went wrong. Try again.",
};

const codeByApiCode: Record<string, JoinActivityErrorCode> = {
  ACTIVITY_NOT_FOUND: "not-found",
  REQUEST_NOT_FOUND: "not-found",
  CANNOT_REQUEST_OWN_ACTIVITY: "own-post",
  ACTIVITY_NOT_OPEN: "closed",
  MATCH_CREATION_CONFLICT: "closed",
  REQUEST_ALREADY_EXISTS: "duplicate",
  // Either member may have blocked the other, and a block is never revealed (FR-20).
  JOIN_REQUEST_NOT_ALLOWED: "not-found",
  REQUEST_NOT_PENDING: "REQUEST_NOT_PENDING",
  REQUESTER_NOT_ACTIVE: "REQUESTER_NOT_ACTIVE",
  MATCH_NOT_ACTIVE: "MATCH_NOT_ACTIVE",
  MATCH_NOT_FOUND: "MATCH_NOT_ACTIVE",
  ACTIVITY_STARTED: "ACTIVITY_STARTED",
};

export function joinActivityError(code: JoinActivityErrorCode): JoinActivityError {
  return new JoinActivityError(code, errorCopy[code]);
}

export function toJoinActivityError(error: unknown): JoinActivityError {
  if (error instanceof JoinActivityError) return error;
  if (!isAxiosError(error)) return joinActivityError("UNKNOWN");
  if (!error.response) return joinActivityError("NETWORK");
  const { status, data } = error.response;
  const apiCode = (data as { detail?: { code?: string } } | undefined)?.detail?.code;
  if (status === 401) return joinActivityError("SESSION_EXPIRED");
  if (apiCode && codeByApiCode[apiCode]) return joinActivityError(codeByApiCode[apiCode]);
  if (status === 429) return joinActivityError("RATE_LIMITED");
  if (status === 404) return joinActivityError("not-found");
  if (status === 400 || status === 422) return joinActivityError("INVALID_REQUEST");
  return joinActivityError("UNKNOWN");
}

// ---- Service ----------------------------------------------------------------

async function call<T>(request: () => Promise<{ data: T }>): Promise<T> {
  try {
    return (await request()).data;
  } catch (error) {
    throw toJoinActivityError(error);
  }
}

export function createJoinActivityService(
  client: Pick<AxiosInstance, "get" | "post" | "delete"> = apiClient,
): JoinActivityService {
  return {
    async getFeed(query) {
      const params: Record<string, string | number> = {};
      if (query.category) params.category = query.category;
      if (query.from !== undefined) params.from = query.from;
      if (query.to !== undefined) params.to = query.to;
      if (query.cursor) params.cursor = query.cursor;
      const body = await call(() => client.get<FeedPageBody>("/activities", { params }));
      return { items: body.items, nextCursor: body.next_cursor, hasMore: body.has_more };
    },
    async getMember(memberId) {
      const body = await call(() => client.get<MemberProfileBody>(`/users/${memberId}/profile`));
      return {
        name: body.display_name?.trim() || UNKNOWN_MEMBER.name,
        department: body.department || body.faculty || "",
      };
    },
    getMyActivities() {
      return call(() => client.get<OwnActivityBody[]>("/activities/mine"));
    },
    async getBlockedMemberIds() {
      const body = await call(() => client.get<{ user_id: number }[]>("/blocks"));
      return body.map((member) => member.user_id);
    },
    getIncomingRequests(activityId) {
      return call(() => client.get<IncomingJoinRequestBody[]>(`/activities/${activityId}/requests`));
    },
    async getInbox() {
      try {
        return (await client.get<IncomingJoinRequestBody[]>("/requests/incoming")).data;
      } catch (error) {
        const status = isAxiosError(error) ? error.response?.status : undefined;
        if (status === 404 || status === 405) return null;
        throw toJoinActivityError(error);
      }
    },
    getSentRequests() {
      return call(() => client.get<JoinRequestBody[]>("/requests/sent"));
    },
    sendJoinRequest(activityId, message) {
      return call(() =>
        client.post<JoinRequestBody>(`/activities/${activityId}/requests`, { request_message: message.trim() }),
      );
    },
    async withdrawRequest(requestId) {
      await call(() => client.delete(`/requests/${requestId}`));
    },
    async cancelMatch(matchId) {
      await call(() => client.post(`/matches/${matchId}/cancel`));
    },
    async acceptRequest(requestId) {
      await call(() => client.post(`/requests/${requestId}/accept`));
    },
    async rejectRequest(requestId) {
      await call(() => client.post(`/requests/${requestId}/reject`));
    },
  };
}
