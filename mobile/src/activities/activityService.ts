import { isAxiosError, type AxiosInstance } from "axios";
import { useMemo } from "react";
import { apiClient } from "../api/client";
import { useOptionalAuth } from "../auth/AuthContext";
import type { ActivityCategory } from "../prototype/PrototypeData";

// WBS-4.3b: Add Activity and the member's own posts (FR-06, FR-07, FR-08),
// connected to the post API (WBS-4.2) and the venue list (WBS-4.1).
// The access token is added by the shared client.

// ---- API bodies -------------------------------------------------------------

/** The member's own post (`ActivityOut` in app/activities/schemas.py). */
export type OwnActivityBody = {
  id: number;
  category: string;
  venue: { id: number; name: string };
  /** YYYY-MM-DD */
  planned_date: string;
  /** HH:MM:SS */
  start_time: string;
  end_time: string;
  note: string | null;
  status: "OPEN" | "MATCHED" | "CLOSED";
};

type VenueBody = { id: number; name: string; category: string };

// ---- Screen models ----------------------------------------------------------

export type VenueOption = { id: number; name: string };

export type PostInput = {
  category: ActivityCategory;
  venueId: number;
  /** YYYY-MM-DD */
  date: string;
  /** HH:MM */
  start: string;
  end: string;
  note: string;
};

/** Only the fields that changed; the server checks the time window only when it changes. */
export type PostChanges = Partial<PostInput>;

export type ActivityService = {
  getVenues(category: ActivityCategory): Promise<VenueOption[]>;
  listMine(): Promise<OwnActivityBody[]>;
  get(activityId: number): Promise<OwnActivityBody>;
  create(input: PostInput): Promise<OwnActivityBody>;
  update(activityId: number, changes: PostChanges): Promise<OwnActivityBody>;
  remove(activityId: number): Promise<void>;
};

// ---- Errors -----------------------------------------------------------------

/** The form field a refused post is about; no field means the whole form. */
export type PostField = "venue" | "start" | "end";

export type ActivityErrorCode =
  | "UNKNOWN_CATEGORY"
  | "UNKNOWN_VENUE"
  | "VENUE_CATEGORY_MISMATCH"
  | "PAST_WINDOW"
  | "START_IN_PAST"
  | "INVALID_WINDOW"
  | "CROSSES_MIDNIGHT"
  | "OVERLAPPING_POST"
  | "POST_NOT_OPEN"
  | "POST_NOT_FOUND"
  | "SESSION_EXPIRED"
  | "INVALID_POST"
  | "RATE_LIMITED"
  | "NETWORK"
  | "UNKNOWN";

export class ActivityApiError extends Error {
  constructor(
    readonly code: ActivityErrorCode,
    message: string,
    readonly field?: PostField,
  ) {
    super(message);
    this.name = "ActivityApiError";
  }
}

// The same wording as the form's own checks (postRules.ts) and the API.
const errorCopy: Record<ActivityErrorCode, { message: string; field?: PostField }> = {
  UNKNOWN_CATEGORY: { message: "Choose library, gym, or cafeteria as the category." },
  UNKNOWN_VENUE: { message: "Choose a venue from the list.", field: "venue" },
  VENUE_CATEGORY_MISMATCH: { message: "This venue does not belong to the chosen category.", field: "venue" },
  PAST_WINDOW: { message: "This time window has already passed. Choose a later time.", field: "end" },
  START_IN_PAST: { message: "The start time has already passed. Choose a time from now on.", field: "start" },
  INVALID_WINDOW: { message: "The end time must be after the start time.", field: "end" },
  CROSSES_MIDNIGHT: { message: "The activity must end by 23:59 of the planned day.", field: "end" },
  OVERLAPPING_POST: { message: "You already have an open plan in this time window." },
  POST_NOT_OPEN: { message: "This plan is already matched, so it can't be changed or deleted." },
  POST_NOT_FOUND: { message: "This plan has ended or was removed." },
  SESSION_EXPIRED: { message: "Your session has ended. Sign in again." },
  RATE_LIMITED: { message: "Too many requests. Wait a moment and try again." },
  INVALID_POST: { message: "Check the details and try again." },
  NETWORK: { message: "Can’t reach CampusMatcher. Check your connection and try again." },
  UNKNOWN: { message: "Something went wrong. Try again." },
};

function activityError(code: ActivityErrorCode): ActivityApiError {
  const copy = errorCopy[code];
  return new ActivityApiError(code, copy.message, copy.field);
}

export function toActivityApiError(error: unknown): ActivityApiError {
  if (error instanceof ActivityApiError) return error;
  if (!isAxiosError(error)) return activityError("UNKNOWN");
  if (!error.response) return activityError("NETWORK");
  const { status, data } = error.response;
  if (status === 401) return activityError("SESSION_EXPIRED");
  const detail = (data as { detail?: unknown } | undefined)?.detail;
  const code = typeof detail === "object" && detail !== null && "code" in detail ? (detail as { code: unknown }).code : undefined;
  // FR-35: only the API knows which post overlaps, so its message is shown.
  const message = (detail as { message?: unknown } | undefined)?.message;
  if (code === "OVERLAPPING_POST" && typeof message === "string" && message) return new ActivityApiError(code, message);
  if (typeof code === "string" && code in errorCopy) return activityError(code as ActivityErrorCode);
  if (status === 429) return activityError("RATE_LIMITED");
  if (status === 404) return activityError("POST_NOT_FOUND");
  if (status === 400 || status === 422) return activityError("INVALID_POST");
  return activityError("UNKNOWN");
}

// ---- Service ----------------------------------------------------------------

async function call<T>(request: () => Promise<{ data: T }>): Promise<T> {
  try {
    return (await request()).data;
  } catch (error) {
    throw toActivityApiError(error);
  }
}

/** A blank note is the same as no note. */
function cleanNote(note: string): string | null {
  return note.trim() || null;
}

function toBody(changes: PostChanges): Record<string, unknown> {
  const body: Record<string, unknown> = {};
  if (changes.category !== undefined) body.category = changes.category;
  if (changes.venueId !== undefined) body.venue_id = changes.venueId;
  if (changes.date !== undefined) body.planned_date = changes.date;
  if (changes.start !== undefined) body.start_time = changes.start;
  if (changes.end !== undefined) body.end_time = changes.end;
  if (changes.note !== undefined) body.note = cleanNote(changes.note);
  return body;
}

type ActivityHttpClient = Pick<AxiosInstance, "get" | "post" | "patch" | "delete">;

export function createActivityService(client: ActivityHttpClient = apiClient): ActivityService {
  return {
    async getVenues(category) {
      // The trailing slash avoids a redirect: the venue route is "/venues/".
      const body = await call(() => client.get<VenueBody[]>("/venues/", { params: { category } }));
      return body.map(({ id, name }) => ({ id, name }));
    },
    listMine() {
      return call(() => client.get<OwnActivityBody[]>("/activities/mine"));
    },
    get(activityId) {
      return call(() => client.get<OwnActivityBody>(`/activities/${activityId}`));
    },
    create(input) {
      return call(() => client.post<OwnActivityBody>("/activities", toBody(input)));
    },
    update(activityId, changes) {
      return call(() => client.patch<OwnActivityBody>(`/activities/${activityId}`, toBody(changes)));
    },
    async remove(activityId) {
      await call(() => client.delete(`/activities/${activityId}`));
    },
  };
}

export const defaultActivityService = createActivityService();

// ---- Session ----------------------------------------------------------------

export type PostOwner = { id: string; name: string };

/**
 * The signed-in member in API mode, or null in demo mode (the screens then
 * keep the prototype data).
 */
export function usePostOwner(): PostOwner | null {
  const auth = useOptionalAuth();
  const user = auth?.mode === "api" ? auth.session?.user : undefined;
  const id = user?.id;
  const name = user?.displayName;
  return useMemo(() => (id !== undefined && name !== undefined ? { id: String(id), name } : null), [id, name]);
}
