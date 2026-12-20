import { isAxiosError, type AxiosInstance } from "axios";
import { apiClient } from "../api/client";
import type { ReportReason } from "../prototype/PrototypeData";

// WBS-8.2b: blocking, reporting, and the administrator's report review,
// connected to the moderation API (WBS-8.1, FR-20 to FR-23, FR-30).
// The access token is added by the shared client.

// ---- API bodies -------------------------------------------------------------

export type ApiReportReason = "HARASSMENT" | "SPAM" | "INAPPROPRIATE_BEHAVIOR" | "OTHER";
export type ApiReportStatus = "PENDING" | "REVIEWING" | "RESOLVED" | "DISMISSED";
export type SuspensionDuration = "1_DAY" | "7_DAYS" | "PERMANENT";

export type MemberProfileBody = {
  user_id: number;
  display_name: string | null;
  faculty: string | null;
  department: string | null;
  blocked_by_me: boolean;
};

export type BlockedMemberBody = { user_id: number; display_name: string | null; blocked_at: string };

/** `ReportOut` in app/moderation/schemas.py. */
export type ReportBody = {
  id: number;
  reason: ApiReportReason;
  details: string | null;
  status: ApiReportStatus;
  created_at: string;
  reviewed_at: string | null;
  /** null after the member deleted their account (FR-25). */
  reporter: { user_id: number; display_name: string | null } | null;
  reported_member: {
    user_id: number;
    display_name: string | null;
    email: string;
    status: string;
    suspended_until: string | null;
  } | null;
  post: {
    id: number;
    category: string;
    venue: string;
    planned_date: string;
    start_time: string;
    end_time: string;
    note: string | null;
    status: string;
  } | null;
  earlier_report_count: number;
};

/** `ReportEvidenceOut`: what the report saved when it was submitted (FR-29). */
export type ReportEvidenceBody = {
  post: ReportBody["post"];
  reported_member_profile: {
    user_id: number;
    display_name: string | null;
    faculty: string | null;
    department: string | null;
    interests: string[];
  };
  messages: { sender_id: number; content: string; sent_at: string | null }[];
};

/** `ReportDetailOut`; the evidence is null once the report is handled or 7 days old. */
export type ReportDetailBody = ReportBody & { evidence: ReportEvidenceBody | null };

// ---- Screen models ----------------------------------------------------------

export type MemberCard = { id: string; name: string; department: string; blockedByMe: boolean };

export type BlockedMember = { id: string; name: string };

export type AdminReport = {
  id: string;
  reason: ReportReason;
  details: string;
  status: "pending" | "resolved" | "dismissed";
  submitted: string;
  reporter: string;
  /** null when the member deleted their account: nobody is left to suspend. */
  reportedMemberId: string | null;
  reportedMember: string;
  reportedMemberSuspended: boolean;
  /** "Suspended until 18 Dec, 14:00" or "Suspended permanently", while suspended. */
  suspension: string | null;
  /** "Activity post · <venue>" for a post report, otherwise the member's name. */
  title: string;
  isPostReport: boolean;
  earlierReportCount: number;
};

/** The evidence saved with a report, as the admin screen shows it. */
export type ReportEvidence = {
  post: { title: string; when: string; note: string } | null;
  profile: { name: string; department: string; interests: string[] };
  messages: { id: string; from: string; byReportedMember: boolean; text: string; sent: string }[];
};

export type NewApiReport = {
  reportedUserId?: string;
  postId?: string;
  reason: ReportReason;
  details: string;
};

export type ReportTab = "open" | "handled";

export type ModerationErrorCode =
  | "SESSION_EXPIRED"
  | "ADMIN_ONLY"
  | "NOT_FOUND"
  | "CANNOT_BLOCK_SELF"
  | "CANNOT_REPORT_SELF"
  | "REPORT_ALREADY_HANDLED"
  | "CANNOT_SUSPEND_ADMIN"
  | "NOT_SUSPENDED"
  | "RATE_LIMITED"
  | "INVALID"
  | "NETWORK"
  | "UNKNOWN";

export class ModerationError extends Error {
  constructor(readonly code: ModerationErrorCode, message: string) {
    super(message);
    this.name = "ModerationError";
  }
}

export type ModerationService = {
  getMember(memberId: string): Promise<MemberCard>;
  block(memberId: string): Promise<void>;
  unblock(memberId: string): Promise<void>;
  listBlocked(): Promise<BlockedMember[]>;
  report(report: NewApiReport): Promise<void>;
  listReports(tab: ReportTab): Promise<AdminReport[]>;
  dismissReport(reportId: string): Promise<void>;
  suspendFromReport(reportId: string, duration: SuspensionDuration): Promise<void>;
  /** The evidence of a report (FR-29), or null when it no longer exists. */
  getEvidence(reportId: string): Promise<ReportEvidence | null>;
  /** FR-22: ends a suspension early; the member can log in again. */
  liftSuspension(memberId: string): Promise<void>;
};

// ---- Mapping ----------------------------------------------------------------

const UNKNOWN_NAME = "İTÜ member";
const DELETED_NAME = "Deleted account";

const nameOf = (member: { display_name: string | null } | null) =>
  member ? member.display_name?.trim() || UNKNOWN_NAME : DELETED_NAME;

const reasonToApi: Record<ReportReason, ApiReportReason> = {
  Harassment: "HARASSMENT",
  Spam: "SPAM",
  "Inappropriate behavior": "INAPPROPRIATE_BEHAVIOR",
  Other: "OTHER",
};

const reasonFromApi: Record<ApiReportReason, ReportReason> = {
  HARASSMENT: "Harassment",
  SPAM: "Spam",
  INAPPROPRIATE_BEHAVIOR: "Inappropriate behavior",
  OTHER: "Other",
};

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

const clock = (date: Date) => `${String(date.getHours()).padStart(2, "0")}:${String(date.getMinutes()).padStart(2, "0")}`;

/** "18 Dec, 14:00" for an ISO time stamp, in local time. */
export function dateTimeLabel(iso: string): string {
  const date = new Date(iso);
  return `${date.getDate()} ${MONTHS[date.getMonth()]}, ${clock(date)}`;
}

export function suspensionLabel(member: ReportBody["reported_member"]): string | null {
  if (member?.status !== "SUSPENDED") return null;
  return member.suspended_until ? `Suspended until ${dateTimeLabel(member.suspended_until)}` : "Suspended permanently";
}

/** "Today", "Yesterday", or "3 Dec" for an ISO time stamp. */
export function submittedLabel(createdAt: string, today: Date = new Date()): string {
  const created = new Date(createdAt);
  const day = (value: Date) => new Date(value.getFullYear(), value.getMonth(), value.getDate()).getTime();
  const days = Math.round((day(today) - day(created)) / 86_400_000);
  if (days === 0) return "Today";
  if (days === 1) return "Yesterday";
  return `${created.getDate()} ${MONTHS[created.getMonth()]}`;
}

export function toReportBody(report: NewApiReport) {
  const details = report.details.trim();
  return {
    ...(report.reportedUserId !== undefined ? { reported_user_id: Number(report.reportedUserId) } : {}),
    ...(report.postId !== undefined ? { post_id: Number(report.postId) } : {}),
    reason: reasonToApi[report.reason],
    ...(details ? { details } : {}),
  };
}

export function fromReportBody(body: ReportBody, today?: Date): AdminReport {
  const reportedMember = nameOf(body.reported_member);
  return {
    id: String(body.id),
    reason: reasonFromApi[body.reason],
    details: body.details ?? "",
    // REVIEWING is still open for the administrator.
    status: body.status === "RESOLVED" ? "resolved" : body.status === "DISMISSED" ? "dismissed" : "pending",
    submitted: submittedLabel(body.created_at, today),
    reporter: nameOf(body.reporter),
    reportedMemberId: body.reported_member ? String(body.reported_member.user_id) : null,
    reportedMember,
    reportedMemberSuspended: body.reported_member?.status === "SUSPENDED",
    suspension: suspensionLabel(body.reported_member),
    title: body.post ? `Activity post · ${body.post.venue}` : reportedMember,
    isPostReport: body.post !== null,
    earlierReportCount: body.earlier_report_count,
  };
}

export function fromEvidenceBody(body: ReportDetailBody): ReportEvidence | null {
  const evidence = body.evidence;
  if (!evidence) return null;
  const profile = evidence.reported_member_profile;
  const reportedName = profile.display_name?.trim() || nameOf(body.reported_member);
  const reporterName = nameOf(body.reporter);
  const post = evidence.post;
  return {
    post: post
      ? {
          title: `${post.category} · ${post.venue}`,
          when: `${post.planned_date.split("-").reverse().join(".")} · ${post.start_time.slice(0, 5)}–${post.end_time.slice(0, 5)}`,
          note: post.note ?? "",
        }
      : null,
    profile: { name: reportedName, department: profile.department || profile.faculty || "", interests: profile.interests },
    messages: evidence.messages.map((message, index) => {
      const byReportedMember = message.sender_id === profile.user_id;
      return {
        id: String(index),
        from: byReportedMember ? reportedName : !body.reporter || message.sender_id === body.reporter.user_id ? reporterName : UNKNOWN_NAME,
        byReportedMember,
        text: message.content,
        sent: message.sent_at ? dateTimeLabel(message.sent_at) : "",
      };
    }),
  };
}

// ---- Errors -----------------------------------------------------------------

const errorCopy: Record<ModerationErrorCode, string> = {
  SESSION_EXPIRED: "Your session has ended. Sign in again.",
  ADMIN_ONLY: "Only administrators can do this.",
  NOT_FOUND: "This member or activity is no longer available.",
  CANNOT_BLOCK_SELF: "You can’t block yourself.",
  CANNOT_REPORT_SELF: "You can’t report yourself.",
  REPORT_ALREADY_HANDLED: "This report was already handled.",
  CANNOT_SUSPEND_ADMIN: "Administrator accounts can’t be suspended.",
  NOT_SUSPENDED: "This member is no longer suspended.",
  RATE_LIMITED: "Too many requests. Wait a moment and try again.",
  INVALID: "Check the details and try again.",
  NETWORK: "Can’t reach CampusMatcher. Check your connection and try again.",
  UNKNOWN: "Something went wrong. Try again.",
};

const codeByApiCode: Record<string, ModerationErrorCode> = {
  USER_NOT_FOUND: "NOT_FOUND",
  POST_NOT_FOUND: "NOT_FOUND",
  REPORT_NOT_FOUND: "NOT_FOUND",
  PROFILE_NOT_FOUND: "NOT_FOUND",
  CANNOT_BLOCK_SELF: "CANNOT_BLOCK_SELF",
  CANNOT_REPORT_SELF: "CANNOT_REPORT_SELF",
  REPORT_ALREADY_HANDLED: "REPORT_ALREADY_HANDLED",
  CANNOT_SUSPEND_ADMIN: "CANNOT_SUSPEND_ADMIN",
  NOT_SUSPENDED: "NOT_SUSPENDED",
};

export function moderationError(code: ModerationErrorCode): ModerationError {
  return new ModerationError(code, errorCopy[code]);
}

export function toModerationError(error: unknown): ModerationError {
  if (error instanceof ModerationError) return error;
  if (!isAxiosError(error)) return moderationError("UNKNOWN");
  if (!error.response) return moderationError("NETWORK");
  const { status, data } = error.response;
  const apiCode = (data as { detail?: { code?: string } } | undefined)?.detail?.code;
  if (status === 401) return moderationError("SESSION_EXPIRED");
  if (apiCode && codeByApiCode[apiCode]) return moderationError(codeByApiCode[apiCode]);
  if (status === 429) return moderationError("RATE_LIMITED");
  if (status === 403) return moderationError("ADMIN_ONLY");
  if (status === 404) return moderationError("NOT_FOUND");
  if (status === 400 || status === 422) return moderationError("INVALID");
  return moderationError("UNKNOWN");
}

// ---- Service ----------------------------------------------------------------

async function call<T>(request: () => Promise<{ data: T }>): Promise<T> {
  try {
    return (await request()).data;
  } catch (error) {
    throw toModerationError(error);
  }
}

export function createModerationService(
  client: Pick<AxiosInstance, "get" | "post" | "delete"> = apiClient,
  today?: () => Date,
): ModerationService {
  return {
    async getMember(memberId) {
      const body = await call(() => client.get<MemberProfileBody>(`/users/${memberId}/profile`));
      return {
        id: String(body.user_id),
        name: body.display_name?.trim() || UNKNOWN_NAME,
        department: body.department || body.faculty || "",
        blockedByMe: body.blocked_by_me,
      };
    },
    async block(memberId) {
      await call(() => client.post("/blocks", { user_id: Number(memberId) }));
    },
    async unblock(memberId) {
      await call(() => client.delete(`/blocks/${memberId}`));
    },
    async listBlocked() {
      const body = await call(() => client.get<BlockedMemberBody[]>("/blocks"));
      return body.map((item) => ({ id: String(item.user_id), name: item.display_name?.trim() || UNKNOWN_NAME }));
    },
    async report(report) {
      await call(() => client.post("/reports", toReportBody(report)));
    },
    async listReports(tab) {
      const body = await call(() => client.get<ReportBody[]>("/admin/reports", { params: { status: tab } }));
      return body.map((item) => fromReportBody(item, today?.()));
    },
    async dismissReport(reportId) {
      await call(() => client.post(`/admin/reports/${reportId}/dismiss`));
    },
    async suspendFromReport(reportId, duration) {
      await call(() => client.post(`/admin/reports/${reportId}/suspend`, { duration }));
    },
    async getEvidence(reportId) {
      return fromEvidenceBody(await call(() => client.get<ReportDetailBody>(`/admin/reports/${reportId}`)));
    },
    async liftSuspension(memberId) {
      await call(() => client.post(`/admin/users/${memberId}/lift-suspension`));
    },
  };
}
