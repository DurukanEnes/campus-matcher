import { act, fireEvent, render, screen } from "@testing-library/react-native";
import { Alert, type AlertButton } from "react-native";
import { AxiosError, type AxiosResponse, type InternalAxiosRequestConfig } from "axios";
import { AuthProvider } from "../../../mobile/src/auth/AuthContext";
import { createMockAuthService } from "../../../mobile/src/auth/mockAuthService";
import { JoinActivityProvider } from "../../../mobile/src/joinActivity/JoinActivityContext";
import { joinActivityError, type JoinActivityService } from "../../../mobile/src/joinActivity/joinActivityService";
import { ModerationProvider } from "../../../mobile/src/moderation/ModerationContext";
import {
  createModerationService,
  fromEvidenceBody,
  fromReportBody,
  moderationError,
  toModerationError,
  toReportBody,
  type AdminReport,
  type ModerationService,
  type NewApiReport,
  type ReportBody,
  type ReportDetailBody,
  type ReportEvidenceBody,
} from "../../../mobile/src/moderation/moderationService";
import { ProfileProvider } from "../../../mobile/src/profile/ProfileContext";
import { PrototypeProvider } from "../../../mobile/src/prototype/PrototypeData";
import ActivityDetailScreen from "../../../mobile/src/screens/ActivityDetailScreen";
import ActivityFeedScreen from "../../../mobile/src/screens/ActivityFeedScreen";
import { AdminReportsScreen, MemberProfileScreen, SafetyScreen } from "../../../mobile/src/screens/ModerationScreens";
import { ProfileScreen } from "../../../mobile/src/screens/ProfileScreens";
import ReportScreen from "../../../mobile/src/screens/ReportScreen";
import RequestsScreen from "../../../mobile/src/screens/RequestsScreen";

const mockNavigate = jest.fn();
const mockGoBack = jest.fn();
let mockParams: Record<string, string> | undefined;

jest.mock("@react-navigation/native", () => ({
  useNavigation: () => ({ navigate: mockNavigate, goBack: mockGoBack }),
  useRoute: () => ({ params: mockParams }),
  useFocusEffect: (effect: () => void | (() => void)) => {
    const { useEffect } = jest.requireActual("react");
    useEffect(effect, [effect]);
  },
}));

const alertSpy = jest.spyOn(Alert, "alert");

beforeEach(() => {
  mockNavigate.mockClear();
  mockGoBack.mockClear();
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
const ECE = { id: 1, name: "Ece Yılmaz", department: "Architecture" };
const ADA = { id: 2, name: "Ada Demir", department: "Computer Engineering" };
const ADMIN = { id: 9, name: "Selin Admin", department: "" };
const people = [ECE, ADA, ADMIN];

/** An in-memory stand-in for the moderation API and the feed, shared by every member. */
function fakeBackend() {
  const blocks: { blocker: number; blocked: number }[] = [];
  const suspended = new Set<number>();
  const suspendedUntil = new Map<number, string>();
  /** Chat messages between members, saved as evidence when a report is sent. */
  const messages: ReportEvidenceBody["messages"] = [];
  const evidence = new Map<number, ReportEvidenceBody>();
  const posts = [
    { id: 11, owner_id: ADA.id, category: "Gym", venue: "Ayazağa Campus Gym", planned_date: "2026-12-08", start_time: "18:30:00", end_time: "19:30:00", note: "Leg day." },
  ];
  type StoredReport = { id: number; reporter: number; reported: number; postId?: number; reason: ReportBody["reason"]; details: string | null; status: ReportBody["status"] };
  const reports: StoredReport[] = [];
  let nextReportId = 1;

  const personName = (id: number) => people.find((person) => person.id === id)?.name ?? null;
  const toBody = (report: StoredReport): ReportBody => {
    const post = posts.find((item) => item.id === report.postId);
    return {
      id: report.id,
      reason: report.reason,
      details: report.details,
      status: report.status,
      created_at: "2026-12-08T08:00:00Z",
      reviewed_at: null,
      reporter: { user_id: report.reporter, display_name: personName(report.reporter) },
      reported_member: {
        user_id: report.reported,
        display_name: personName(report.reported),
        email: "member@itu.edu.tr",
        status: suspended.has(report.reported) ? "SUSPENDED" : "ACTIVE",
        suspended_until: suspendedUntil.get(report.reported) ?? null,
      },
      post: post ? { ...post, status: "OPEN" } : null,
      earlier_report_count: reports.filter((item) => item.reported === report.reported && item.id !== report.id).length,
    };
  };

  const moderationFor = (viewerId: number): jest.Mocked<ModerationService> => ({
    getMember: jest.fn(async (memberId) => {
      const person = people.find((item) => item.id === Number(memberId));
      if (!person || suspended.has(person.id)) throw moderationError("NOT_FOUND");
      return {
        id: memberId,
        name: person.name,
        department: person.department,
        blockedByMe: blocks.some((block) => block.blocker === viewerId && block.blocked === person.id),
      };
    }),
    block: jest.fn(async (memberId) => {
      blocks.push({ blocker: viewerId, blocked: Number(memberId) });
    }),
    unblock: jest.fn(async (memberId) => {
      const index = blocks.findIndex((block) => block.blocker === viewerId && block.blocked === Number(memberId));
      if (index >= 0) blocks.splice(index, 1);
    }),
    listBlocked: jest.fn(async () =>
      blocks
        .filter((block) => block.blocker === viewerId)
        .map((block) => ({ id: String(block.blocked), name: personName(block.blocked) ?? "İTÜ member" })),
    ),
    report: jest.fn(async (report: NewApiReport) => {
      const body = toReportBody(report);
      const reported = body.post_id !== undefined ? posts.find((post) => post.id === body.post_id)!.owner_id : body.reported_user_id!;
      if (reported === viewerId) throw moderationError("CANNOT_REPORT_SELF");
      const id = nextReportId++;
      reports.push({ id, reporter: viewerId, reported, postId: body.post_id, reason: body.reason, details: body.details ?? null, status: "PENDING" });
      const post = posts.find((item) => item.id === body.post_id);
      const person = people.find((item) => item.id === reported)!;
      evidence.set(id, {
        post: post ? { ...post, status: "OPEN" } : null,
        reported_member_profile: { user_id: reported, display_name: person.name, faculty: null, department: person.department, interests: ["Gym"] },
        messages: messages.filter((message) => [viewerId, reported].includes(message.sender_id)),
      });
    }),
    listReports: jest.fn(async (tab) => {
      if (viewerId !== ADMIN.id) throw moderationError("ADMIN_ONLY");
      return reports
        .filter((report) => (tab === "open" ? report.status === "PENDING" : report.status !== "PENDING"))
        .map((report) => fromReportBody(toBody(report), TODAY));
    }),
    dismissReport: jest.fn(async (reportId) => {
      reports.find((report) => report.id === Number(reportId))!.status = "DISMISSED";
      evidence.delete(Number(reportId));
    }),
    suspendFromReport: jest.fn(async (reportId, duration) => {
      const report = reports.find((item) => item.id === Number(reportId))!;
      report.status = "RESOLVED";
      evidence.delete(report.id);
      suspended.add(report.reported);
      if (duration !== "PERMANENT") suspendedUntil.set(report.reported, "2026-12-15T09:00:00Z");
    }),
    getEvidence: jest.fn(async (reportId) => {
      const report = reports.find((item) => item.id === Number(reportId))!;
      return fromEvidenceBody({ ...toBody(report), evidence: evidence.get(report.id) ?? null });
    }),
    liftSuspension: jest.fn(async (memberId) => {
      if (!suspended.delete(Number(memberId))) throw moderationError("NOT_SUSPENDED");
      suspendedUntil.delete(Number(memberId));
    }),
  });

  const feedFor = (viewerId: number): JoinActivityService => ({
    getFeed: jest.fn(async () => ({
      items: posts.filter(
        (post) =>
          post.owner_id !== viewerId &&
          !suspended.has(post.owner_id) &&
          !blocks.some((block) => (block.blocker === viewerId && block.blocked === post.owner_id) || (block.blocked === viewerId && block.blocker === post.owner_id)),
      ),
      nextCursor: null,
      hasMore: false,
    })),
    getMember: jest.fn(async (id) => {
      const person = people.find((item) => item.id === id);
      if (!person) throw joinActivityError("not-found");
      return { name: person.name, department: person.department };
    }),
    getBlockedMemberIds: jest.fn(async () => []),
    getMyActivities: jest.fn(async () => []),
    getIncomingRequests: jest.fn(async () => []),
    getSentRequests: jest.fn(async () => []),
    withdrawRequest: jest.fn(async () => undefined),
    cancelMatch: jest.fn(async () => undefined),
    sendJoinRequest: jest.fn(async () => {
      throw joinActivityError("UNKNOWN");
    }),
    acceptRequest: jest.fn(async () => undefined),
    rejectRequest: jest.fn(async () => undefined),
  });

  return { reports, blocks, suspended, messages, moderationFor, feedFor };
}

type Backend = ReturnType<typeof fakeBackend>;

const renderAs = (backend: Backend, me: typeof ECE, screens: React.ReactNode, moderation = backend.moderationFor(me.id)) =>
  render(
    <PrototypeProvider>
      <JoinActivityProvider service={backend.feedFor(me.id)} me={me} today={() => TODAY}>
        <ModerationProvider value={{ service: moderation, meId: String(me.id), isAdmin: me.id === ADMIN.id }}>
          {screens}
        </ModerationProvider>
      </JoinActivityProvider>
    </PrototypeProvider>,
  );

describe("blocking (US-12, FR-20, FR-30)", () => {
  test("blocking from a member profile hides their posts and lists them in the block list", async () => {
    const backend = fakeBackend();
    const service = backend.moderationFor(ECE.id);
    mockParams = { memberId: "2", activityId: "11" };
    await renderAs(backend, ECE, <><MemberProfileScreen /><ActivityFeedScreen /><ActivityDetailScreen /></>, service);

    expect(await screen.findByText("Computer Engineering · İTÜ member")).toBeTruthy();
    expect(await screen.findByText("1 plan")).toBeTruthy();

    await fireEvent.press(screen.getByRole("button", { name: "Block Ada Demir" }));
    expect(alertSpy).toHaveBeenCalledWith(
      "Block Ada Demir?",
      // UC-11, step 2: the effect on requests, chats, and a match is explained before the block.
      expect.stringMatching(/join requests.*match.*end.*chats.*deleted/),
      expect.any(Array),
    );
    await pressAlertButton("Block");

    expect(service.block).toHaveBeenCalledWith("2");
    expect(await screen.findByText("You’ve blocked Ada Demir")).toBeTruthy();
    expect(screen.getByText("0 plans")).toBeTruthy();
    expect(screen.getByText("You blocked this member")).toBeTruthy();
    expect(screen.queryByRole("button", { name: /Send join request/ })).toBeNull();

    await fireEvent.press(screen.getByRole("button", { name: "Unblock Ada Demir" }));

    expect(service.unblock).toHaveBeenCalledWith("2");
    expect(await screen.findByText("1 plan")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Block Ada Demir" })).toBeTruthy();
  });

  test("cancelling the confirmation does not block", async () => {
    const backend = fakeBackend();
    const service = backend.moderationFor(ECE.id);
    mockParams = { memberId: "2" };
    await renderAs(backend, ECE, <MemberProfileScreen />, service);
    await screen.findByText("Ada Demir");

    await fireEvent.press(screen.getByRole("button", { name: "Block Ada Demir" }));
    await pressAlertButton("Cancel");

    expect(service.block).not.toHaveBeenCalled();
  });

  test("the block list shows blocked members and unblocks them", async () => {
    const backend = fakeBackend();
    backend.blocks.push({ blocker: ECE.id, blocked: ADA.id });
    const service = backend.moderationFor(ECE.id);
    await renderAs(backend, ECE, <SafetyScreen />, service);

    expect(await screen.findByText("Ada Demir")).toBeTruthy();
    await fireEvent.press(screen.getByRole("button", { name: "Unblock Ada Demir" }));

    expect(service.unblock).toHaveBeenCalledWith("2");
    expect(await screen.findByText("Your block list is clear.")).toBeTruthy();
  });

  test("a profile that can't be loaded offers a retry", async () => {
    const backend = fakeBackend();
    const service = backend.moderationFor(ECE.id);
    service.getMember.mockRejectedValueOnce(moderationError("NETWORK"));
    mockParams = { memberId: "2" };
    await renderAs(backend, ECE, <MemberProfileScreen />, service);

    expect(await screen.findByText("Can’t reach CampusMatcher. Check your connection and try again.")).toBeTruthy();
    await fireEvent.press(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByText("Ada Demir")).toBeTruthy();
  });

  test("the member's own and unknown profiles are unavailable", async () => {
    const backend = fakeBackend();
    mockParams = { memberId: "1" };
    const own = await renderAs(backend, ECE, <MemberProfileScreen />);
    expect(screen.getByText("Profile unavailable")).toBeTruthy();
    await own.unmount();

    mockParams = { memberId: "404" };
    await renderAs(backend, ECE, <MemberProfileScreen />);
    expect(await screen.findByText("Profile unavailable")).toBeTruthy();
  });

  test("the requester's name in the inbox opens their profile", async () => {
    const backend = fakeBackend();
    const feed = backend.feedFor(ADA.id);
    (feed.getMyActivities as jest.Mock).mockResolvedValue([
      { id: 11, category: "Gym", venue: { id: 1, name: "Ayazağa Campus Gym" }, planned_date: "2026-12-08", start_time: "18:30:00", end_time: "19:30:00", note: null, status: "OPEN" },
    ]);
    (feed.getIncomingRequests as jest.Mock).mockResolvedValue([
      { id: 5, activity_id: 11, requester_id: 1, request_message: "Hi!", status: "PENDING", created_at: "", responded_at: null, requester_profile: { full_name: "Ece Yılmaz", faculty: null, department: "Architecture" } },
    ]);
    await render(
      <PrototypeProvider>
        <JoinActivityProvider service={feed} me={ADA} today={() => TODAY}>
          <ModerationProvider value={{ service: backend.moderationFor(ADA.id), meId: "2", isAdmin: false }}>
            <RequestsScreen />
          </ModerationProvider>
        </JoinActivityProvider>
      </PrototypeProvider>,
    );

    await fireEvent.press(await screen.findByRole("button", { name: "View Ece Yılmaz's profile" }));

    expect(mockNavigate).toHaveBeenCalledWith("MemberProfile", { memberId: "1" });
  });
});

describe("reporting (US-13, FR-21)", () => {
  test("a member report sends the reason and details", async () => {
    const backend = fakeBackend();
    const service = backend.moderationFor(ECE.id);
    mockParams = { memberId: "2" };
    await renderAs(backend, ECE, <ReportScreen />, service);

    expect(screen.getByText("REPORTING A MEMBER")).toBeTruthy();
    expect(await screen.findByText("Ada Demir")).toBeTruthy();
    await fireEvent.press(screen.getByRole("button", { name: "Submit private report" }));
    expect(service.report).not.toHaveBeenCalled();

    await fireEvent.press(screen.getByRole("button", { name: "Harassment" }));
    await fireEvent.changeText(screen.getByLabelText("Anything else we should know?"), "  Rude message.  ");
    await fireEvent.press(screen.getByRole("button", { name: "Submit private report" }));

    expect(service.report).toHaveBeenCalledWith({ reportedUserId: "2", reason: "Harassment", details: "  Rude message.  " });
    expect(alertSpy).toHaveBeenCalledWith("Report received", expect.any(String));
    expect(mockGoBack).toHaveBeenCalled();
  });

  test("a post report names the post from the feed and sends its id", async () => {
    const backend = fakeBackend();
    const service = backend.moderationFor(ECE.id);
    mockParams = { activityId: "11" };
    await renderAs(backend, ECE, <><ActivityFeedScreen /><ReportScreen /></>, service);

    expect(await screen.findByText("Gym · Ayazağa Campus Gym")).toBeTruthy();
    expect(screen.getByText("Posted by Ada Demir")).toBeTruthy();
    await fireEvent.press(screen.getByRole("button", { name: "Spam" }));
    await fireEvent.press(screen.getByRole("button", { name: "Submit private report" }));

    expect(service.report).toHaveBeenCalledWith({ postId: "11", reason: "Spam", details: "" });
    expect(backend.reports[0]).toMatchObject({ reported: ADA.id, postId: 11 });
  });

  test("the post detail opens the report form for the post", async () => {
    const backend = fakeBackend();
    mockParams = { activityId: "11" };
    await renderAs(backend, ECE, <><ActivityFeedScreen /><ActivityDetailScreen /></>);
    await screen.findByText("1 plan");

    await fireEvent.press(screen.getByRole("button", { name: "Report this plan" }));

    expect(mockNavigate).toHaveBeenCalledWith("Report", { activityId: "11" });
  });

  test("an error keeps the form open with the reason", async () => {
    const backend = fakeBackend();
    const service = backend.moderationFor(ECE.id);
    service.report.mockRejectedValueOnce(moderationError("NETWORK"));
    mockParams = { memberId: "2" };
    await renderAs(backend, ECE, <ReportScreen />, service);
    await screen.findByText("Ada Demir");

    await fireEvent.press(screen.getByRole("button", { name: "Other" }));
    await fireEvent.press(screen.getByRole("button", { name: "Submit private report" }));

    expect(await screen.findByText("Can’t reach CampusMatcher. Check your connection and try again.")).toBeTruthy();
    expect(mockGoBack).not.toHaveBeenCalled();
    expect(screen.getByRole("button", { name: "Other" }).props.accessibilityState.selected).toBe(true);
  });

  test("members cannot report themselves", async () => {
    const backend = fakeBackend();
    mockParams = { memberId: "1" };
    await renderAs(backend, ECE, <ReportScreen />);

    expect(screen.getByText("You can’t report yourself")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Submit private report" })).toBeNull();
  });
});

describe("admin review (US-14, FR-22, FR-23)", () => {
  async function withReport(reason: NewApiReport["reason"] = "Spam") {
    const backend = fakeBackend();
    await backend.moderationFor(ECE.id).report({ postId: "11", reason, details: "Fake post." });
    return backend;
  }

  test("a member without the administrator role cannot open the report list", async () => {
    const backend = await withReport();
    const service = backend.moderationFor(ECE.id);
    await renderAs(backend, ECE, <AdminReportsScreen />, service);

    expect(screen.getByText("Access refused")).toBeTruthy();
    expect(service.listReports).not.toHaveBeenCalled();
  });

  test("the administrator sees open reports with their details", async () => {
    const backend = await withReport();
    await renderAs(backend, ADMIN, <AdminReportsScreen />);

    expect(await screen.findByText("Spam · Today")).toBeTruthy();
    expect(screen.getAllByText("Activity post · Ayazağa Campus Gym").length).toBeGreaterThan(0);
    expect(screen.getByText("Reported member: Ada Demir")).toBeTruthy();
    expect(screen.getByText("Reported by Ece Yılmaz · Today")).toBeTruthy();
    expect(screen.getByText("Fake post.”")).toBeTruthy();
  });

  test("suspending a reported member resolves the report", async () => {
    const backend = await withReport();
    const service = backend.moderationFor(ADMIN.id);
    await renderAs(backend, ADMIN, <AdminReportsScreen />, service);
    await screen.findByText("Spam · Today");

    await fireEvent.press(screen.getByRole("button", { name: "7 days" }));
    await fireEvent.press(screen.getByRole("button", { name: "Suspend account" }));
    expect(alertSpy).toHaveBeenCalledWith("Suspend Ada Demir for 7 days?", expect.any(String), expect.any(Array));
    await pressAlertButton("Suspend");

    expect(service.suspendFromReport).toHaveBeenCalledWith("1", "7_DAYS");
    expect(await screen.findByText("No open reports.")).toBeTruthy();

    await fireEvent.press(screen.getByRole("button", { name: "Handled" }));
    expect(service.listReports).toHaveBeenLastCalledWith("handled");
    expect(await screen.findByText("RESOLVED")).toBeTruthy();
    expect(screen.getByText("Account suspended")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Suspend account" })).toBeNull();
  });

  test.each([
    ["1 day", "1_DAY"],
    ["7 days", "7_DAYS"],
    ["Permanently", "PERMANENT"],
  ])("FR-22: %s can be chosen on Android, where an alert shows three buttons at most", async (label, duration) => {
    const backend = await withReport();
    const service = backend.moderationFor(ADMIN.id);
    await renderAs(backend, ADMIN, <AdminReportsScreen />, service);
    await fireEvent.press(await screen.findByRole("button", { name: label }));
    await fireEvent.press(screen.getByRole("button", { name: "Suspend account" }));

    expect(alertSpy.mock.calls.at(-1)?.[2]?.length).toBeLessThanOrEqual(3);
    await pressAlertButton("Suspend");
    expect(service.suspendFromReport).toHaveBeenCalledWith("1", duration);
  });

  test("a slow answer for the open tab doesn't replace the handled list", async () => {
    const backend = await withReport();
    const service = backend.moderationFor(ADMIN.id);
    const open = await service.listReports("open");
    let answer!: (reports: AdminReport[]) => void;
    service.listReports.mockImplementationOnce(() => new Promise((resolve) => (answer = resolve)));
    await renderAs(backend, ADMIN, <AdminReportsScreen />, service);
    await fireEvent.press(screen.getByRole("button", { name: "Handled" }));
    await screen.findByText("No handled reports yet.");

    await act(async () => answer(open));

    expect(screen.getByText("No handled reports yet.")).toBeTruthy();
    expect(screen.queryByText("Spam · Today")).toBeNull();
  });

  test("an action that ends after a tab switch reloads the tab that is open", async () => {
    const backend = await withReport();
    const service = backend.moderationFor(ADMIN.id);
    let finish!: () => void;
    service.suspendFromReport.mockImplementationOnce(() => new Promise((resolve) => (finish = resolve)));
    await renderAs(backend, ADMIN, <AdminReportsScreen />, service);
    await fireEvent.press(await screen.findByRole("button", { name: "Suspend account" }));
    const buttons = alertSpy.mock.calls.at(-1)?.[2] as AlertButton[];
    await act(async () => buttons[1].onPress?.());
    await fireEvent.press(screen.getByRole("button", { name: "Handled" }));
    await screen.findByText("No handled reports yet.");

    await act(async () => finish());

    expect(service.listReports).toHaveBeenLastCalledWith("handled");
    expect(await screen.findByText("No handled reports yet.")).toBeTruthy();
  });

  test("FR-29: the administrator sees the evidence saved with the report", async () => {
    const backend = fakeBackend();
    backend.messages.push(
      { sender_id: ECE.id, content: "Hi, is the gym plan still on?", sent_at: "2026-12-08T07:00:00Z" },
      { sender_id: ADA.id, content: "Send me your number first.", sent_at: "2026-12-08T07:05:00Z" },
    );
    await backend.moderationFor(ECE.id).report({ postId: "11", reason: "Harassment", details: "" });
    await renderAs(backend, ADMIN, <AdminReportsScreen />);

    expect(await screen.findByText("Saved when the report was sent")).toBeTruthy();
    expect(screen.getByText("Gym · Ayazağa Campus Gym")).toBeTruthy();
    expect(screen.getByText("08.12.2026 · 18:30–19:30")).toBeTruthy();
    expect(screen.getByText("Leg day.”")).toBeTruthy();
    expect(screen.getByText("Ada Demir · Computer Engineering")).toBeTruthy();
    expect(screen.getByText("Interests: Gym")).toBeTruthy();
    expect(screen.getByText(/^Ece Yılmaz · .*: Hi, is the gym plan still on\?$/)).toBeTruthy();
    expect(screen.getByText(/^Ada Demir · .*: Send me your number first\.$/)).toBeTruthy();
  });

  test("a handled report says that its evidence was deleted", async () => {
    const backend = await withReport();
    await renderAs(backend, ADMIN, <AdminReportsScreen />);
    await fireEvent.press(await screen.findByRole("button", { name: "Dismiss report" }));
    await screen.findByText("No open reports.");

    await fireEvent.press(screen.getByRole("button", { name: "Handled" }));

    expect(await screen.findByText("The evidence was deleted when the report was handled.")).toBeTruthy();
  });

  test("evidence that couldn't be loaded can be loaded again", async () => {
    const backend = await withReport();
    const service = backend.moderationFor(ADMIN.id);
    service.getEvidence.mockRejectedValueOnce(moderationError("NETWORK"));
    await renderAs(backend, ADMIN, <AdminReportsScreen />, service);

    expect(await screen.findByText("We couldn’t load the evidence")).toBeTruthy();
    await fireEvent.press(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByText("Saved when the report was sent")).toBeTruthy();
  });

  test("FR-22: the administrator lifts a suspension after confirming", async () => {
    const backend = await withReport();
    const service = backend.moderationFor(ADMIN.id);
    await renderAs(backend, ADMIN, <AdminReportsScreen />, service);
    await fireEvent.press(await screen.findByRole("button", { name: "7 days" }));
    await fireEvent.press(screen.getByRole("button", { name: "Suspend account" }));
    await pressAlertButton("Suspend");
    await screen.findByText("No open reports.");
    await fireEvent.press(screen.getByRole("button", { name: "Handled" }));
    expect(await screen.findByText(/^Suspended until \d+ Dec, \d\d:\d\d$/)).toBeTruthy();

    await fireEvent.press(screen.getByRole("button", { name: "Lift suspension" }));
    expect(alertSpy).toHaveBeenLastCalledWith("Lift the suspension of Ada Demir?", expect.any(String), expect.any(Array));
    await pressAlertButton("Lift");

    expect(service.liftSuspension).toHaveBeenCalledWith("2");
    expect(backend.suspended.has(ADA.id)).toBe(false);
    await screen.findByText("RESOLVED");
    expect(screen.queryByText("Account suspended")).toBeNull();
    expect(screen.queryByRole("button", { name: "Lift suspension" })).toBeNull();
  });

  test("a permanent suspension says so, and a suspension lifted meanwhile is explained", async () => {
    const backend = await withReport();
    const service = backend.moderationFor(ADMIN.id);
    await service.suspendFromReport("1", "PERMANENT");
    await renderAs(backend, ADMIN, <AdminReportsScreen />, service);
    await fireEvent.press(screen.getByRole("button", { name: "Handled" }));
    expect(await screen.findByText("Suspended permanently")).toBeTruthy();

    service.liftSuspension.mockRejectedValueOnce(moderationError("NOT_SUSPENDED"));
    await fireEvent.press(screen.getByRole("button", { name: "Lift suspension" }));
    await pressAlertButton("Lift");

    expect(await screen.findByText("This member is no longer suspended.")).toBeTruthy();
  });

  test("cancelling a suspension changes nothing", async () => {
    const backend = await withReport();
    const service = backend.moderationFor(ADMIN.id);
    await renderAs(backend, ADMIN, <AdminReportsScreen />, service);
    await screen.findByText("Spam · Today");

    await fireEvent.press(screen.getByRole("button", { name: "Suspend account" }));
    await pressAlertButton("Cancel");

    expect(service.suspendFromReport).not.toHaveBeenCalled();
    expect(screen.getByText("Spam · Today")).toBeTruthy();
  });

  test("dismissing a report closes it without suspending the member", async () => {
    const backend = await withReport();
    const service = backend.moderationFor(ADMIN.id);
    await renderAs(backend, ADMIN, <AdminReportsScreen />, service);
    await screen.findByText("Spam · Today");

    await fireEvent.press(screen.getByRole("button", { name: "Dismiss report" }));

    expect(service.dismissReport).toHaveBeenCalledWith("1");
    expect(await screen.findByText("No open reports.")).toBeTruthy();
    await fireEvent.press(screen.getByRole("button", { name: "Handled" }));
    expect(await screen.findByText("DISMISSED")).toBeTruthy();
    expect(screen.queryByText("Account suspended")).toBeNull();
  });

  test("a report of a deleted account can be dismissed but not suspended", async () => {
    const backend = await withReport();
    const service = backend.moderationFor(ADMIN.id);
    const [report] = await service.listReports("open");
    service.listReports.mockResolvedValue([{ ...report, reportedMemberId: null, reportedMember: "Deleted account" }]);
    await renderAs(backend, ADMIN, <AdminReportsScreen />, service);

    expect(await screen.findByText("This member deleted their account, so there is no account to suspend.")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Suspend account" })).toBeNull();
    await fireEvent.press(screen.getByRole("button", { name: "Dismiss report" }));
    expect(service.dismissReport).toHaveBeenCalledWith(report.id);
  });

  test("an already handled report shows the reason and reloads", async () => {
    const backend = await withReport();
    const service = backend.moderationFor(ADMIN.id);
    service.dismissReport.mockRejectedValueOnce(moderationError("REPORT_ALREADY_HANDLED"));
    await renderAs(backend, ADMIN, <AdminReportsScreen />, service);
    await screen.findByText("Spam · Today");

    await fireEvent.press(screen.getByRole("button", { name: "Dismiss report" }));

    expect(await screen.findByText("This report was already handled.")).toBeTruthy();
    expect(service.listReports).toHaveBeenCalledTimes(2);
  });

  test("the profile shows 'Review reports' from the session role, without the prototype switch", async () => {
    const backend = fakeBackend();
    const renderProfile = (me: typeof ECE) =>
      render(
        <AuthProvider service={createMockAuthService()}>
          <PrototypeProvider>
            <ProfileProvider>
              <ModerationProvider value={{ service: backend.moderationFor(me.id), meId: String(me.id), isAdmin: me.id === ADMIN.id }}>
                <ProfileScreen />
              </ModerationProvider>
            </ProfileProvider>
          </PrototypeProvider>
        </AuthProvider>,
      );

    const member = await renderProfile(ECE);
    expect(screen.queryByRole("button", { name: /Review reports/ })).toBeNull();
    expect(screen.queryByRole("button", { name: "Administrator" })).toBeNull();
    await member.unmount();

    await renderProfile(ADMIN);
    expect(screen.getByRole("button", { name: /Review reports/ })).toBeTruthy();
  });
});

test("WBS-8.2b done: a member reports a post and an administrator suspends its host from the app", async () => {
  const backend = fakeBackend();

  // Ece reports Ada's post from the feed.
  mockParams = { activityId: "11" };
  const ece = await renderAs(backend, ECE, <><ActivityFeedScreen /><ReportScreen /></>);
  await screen.findByText("Posted by Ada Demir");
  await fireEvent.press(screen.getByRole("button", { name: "Harassment" }));
  await fireEvent.press(screen.getByRole("button", { name: "Submit private report" }));
  await ece.unmount();

  // The administrator suspends Ada from the report.
  mockParams = undefined;
  const admin = await renderAs(backend, ADMIN, <AdminReportsScreen />);
  await fireEvent.press(await screen.findByRole("button", { name: "Permanently" }));
  await fireEvent.press(screen.getByRole("button", { name: "Suspend account" }));
  await pressAlertButton("Suspend");
  expect(await screen.findByText("No open reports.")).toBeTruthy();
  expect(backend.suspended.has(ADA.id)).toBe(true);
  await admin.unmount();

  // Ada's post is gone from Ece's feed.
  await renderAs(backend, ECE, <ActivityFeedScreen />);
  expect(await screen.findByText("No plans match just yet.")).toBeTruthy();
});

const detailBody: ReportDetailBody = {
  id: 5,
  reason: "HARASSMENT",
  details: null,
  status: "PENDING",
  created_at: "2026-12-08T08:00:00Z",
  reviewed_at: null,
  reporter: { user_id: 1, display_name: null },
  reported_member: { user_id: 2, display_name: "Ada Demir", email: "ada@itu.edu.tr", status: "ACTIVE", suspended_until: null },
  post: null,
  earlier_report_count: 0,
  evidence: {
    post: null,
    reported_member_profile: { user_id: 2, display_name: null, faculty: "Faculty of Science", department: null, interests: [] },
    messages: [
      { sender_id: 1, content: "Hello", sent_at: null },
      { sender_id: 2, content: "Go away", sent_at: "2026-12-08T07:00:00Z" },
    ],
  },
};

describe("API client", () => {
  const ok = <T,>(data: T) => Promise.resolve({ data } as AxiosResponse<T>);
  const client = () => ({ get: jest.fn(() => ok([] as unknown)), post: jest.fn(() => ok({})), delete: jest.fn(() => ok({})) });

  function httpError(status: number, code?: string) {
    const config = { headers: {} } as InternalAxiosRequestConfig;
    const response = { status, data: code ? { detail: { code, message: code } } : {}, headers: {}, config, statusText: "" };
    return new AxiosError("Request failed", "ERR_BAD_REQUEST", config, {}, response as AxiosResponse);
  }

  test("uses the block, report, and admin endpoints", async () => {
    const http = client();
    const service = createModerationService(http);

    await service.block("2");
    await service.unblock("2");
    await service.listBlocked();
    await service.report({ postId: "11", reason: "Inappropriate behavior", details: " " });
    await service.listReports("handled");
    await service.dismissReport("4");
    await service.suspendFromReport("5", "PERMANENT");
    http.get.mockImplementationOnce(() => ok(detailBody as unknown));
    expect((await service.getEvidence("5"))?.profile.name).toBe("Ada Demir");
    await service.liftSuspension("2");

    expect(http.post).toHaveBeenNthCalledWith(1, "/blocks", { user_id: 2 });
    expect(http.delete).toHaveBeenCalledWith("/blocks/2");
    expect(http.get).toHaveBeenNthCalledWith(1, "/blocks");
    expect(http.post).toHaveBeenNthCalledWith(2, "/reports", { post_id: 11, reason: "INAPPROPRIATE_BEHAVIOR" });
    expect(http.get).toHaveBeenNthCalledWith(2, "/admin/reports", { params: { status: "handled" } });
    expect(http.post).toHaveBeenNthCalledWith(3, "/admin/reports/4/dismiss");
    expect(http.post).toHaveBeenNthCalledWith(4, "/admin/reports/5/suspend", { duration: "PERMANENT" });
    expect(http.get).toHaveBeenNthCalledWith(3, "/admin/reports/5");
    expect(http.post).toHaveBeenNthCalledWith(5, "/admin/users/2/lift-suspension");
  });

  test("reads a member's profile with the block state", async () => {
    const http = client();
    http.get.mockImplementation(() =>
      ok({ user_id: 2, display_name: "Ada Demir", faculty: "Faculty of Computer and Informatics", department: null, blocked_by_me: true } as unknown),
    );
    expect(await createModerationService(http).getMember("2")).toEqual({
      id: "2", name: "Ada Demir", department: "Faculty of Computer and Informatics", blockedByMe: true,
    });
    expect(http.get).toHaveBeenCalledWith("/users/2/profile");
  });

  test("maps the API's error codes", () => {
    expect(toModerationError(httpError(400, "CANNOT_BLOCK_SELF")).code).toBe("CANNOT_BLOCK_SELF");
    expect(toModerationError(httpError(400, "CANNOT_REPORT_SELF")).code).toBe("CANNOT_REPORT_SELF");
    expect(toModerationError(httpError(409, "REPORT_ALREADY_HANDLED")).code).toBe("REPORT_ALREADY_HANDLED");
    expect(toModerationError(httpError(400, "CANNOT_SUSPEND_ADMIN")).code).toBe("CANNOT_SUSPEND_ADMIN");
    expect(toModerationError(httpError(409, "NOT_SUSPENDED")).code).toBe("NOT_SUSPENDED");
    expect(toModerationError(httpError(429, "RATE_LIMITED")).message).toBe("Too many requests. Wait a moment and try again.");
    expect(toModerationError(httpError(404, "USER_NOT_FOUND")).code).toBe("NOT_FOUND");
    expect(toModerationError(httpError(403)).code).toBe("ADMIN_ONLY");
    expect(toModerationError(httpError(401)).code).toBe("SESSION_EXPIRED");
    expect(toModerationError(new AxiosError("Network Error", "ERR_NETWORK")).code).toBe("NETWORK");
  });
});

describe("mapping", () => {
  const body: ReportBody = {
    id: 3,
    reason: "INAPPROPRIATE_BEHAVIOR",
    details: null,
    status: "REVIEWING",
    created_at: "2026-12-03T09:00:00Z",
    reviewed_at: null,
    reporter: { user_id: 1, display_name: null },
    reported_member: { user_id: 2, display_name: "Ada Demir", email: "ada@itu.edu.tr", status: "ACTIVE", suspended_until: null },
    post: null,
    earlier_report_count: 2,
  };

  test("a report reads like the prototype's report", () => {
    expect(fromReportBody(body, TODAY)).toEqual<AdminReport>({
      id: "3",
      reason: "Inappropriate behavior",
      details: "",
      status: "pending",
      submitted: "3 Dec",
      reporter: "İTÜ member",
      reportedMemberId: "2",
      reportedMember: "Ada Demir",
      reportedMemberSuspended: false,
      suspension: null,
      title: "Ada Demir",
      isPostReport: false,
      earlierReportCount: 2,
    });
  });

  test("a suspension shows its end, or that it is permanent", () => {
    const suspendedMember = (until: string | null) => ({ ...body, reported_member: { ...body.reported_member, status: "SUSPENDED", suspended_until: until } });
    expect(fromReportBody(suspendedMember(null), TODAY).suspension).toBe("Suspended permanently");
    expect(fromReportBody(suspendedMember("2026-12-15T09:00:00Z"), TODAY).suspension).toMatch(/^Suspended until 1[56] Dec, \d\d:\d\d$/);
  });

  test("the evidence names who wrote each message; none means it was deleted", () => {
    const evidence = fromEvidenceBody(detailBody);
    expect(evidence).toMatchObject({
      post: null,
      profile: { name: "Ada Demir", department: "Faculty of Science", interests: [] },
      messages: [
        { from: "İTÜ member", byReportedMember: false, text: "Hello" },
        { from: "Ada Demir", byReportedMember: true, text: "Go away" },
      ],
    });
    expect(fromEvidenceBody({ ...detailBody, evidence: null })).toBeNull();
  });

  test("FR-25: a report of a deleted account keeps its evidence and names the account as deleted", () => {
    const report = fromReportBody({ ...body, reporter: null, reported_member: null }, TODAY);
    expect(report).toMatchObject({
      reporter: "Deleted account",
      reportedMemberId: null,
      reportedMember: "Deleted account",
      reportedMemberSuspended: false,
      suspension: null,
      title: "Deleted account",
    });
    const saved = {
      ...detailBody.evidence!,
      reported_member_profile: { ...detailBody.evidence!.reported_member_profile, display_name: "Ada Demir" },
    };
    const evidence = fromEvidenceBody({ ...detailBody, reporter: null, reported_member: null, evidence: saved });
    expect(evidence).toMatchObject({
      profile: { name: "Ada Demir" },
      messages: [{ from: "Deleted account", byReportedMember: false }, { from: "Ada Demir", byReportedMember: true }],
    });
  });

  test("the request body leaves out empty details", () => {
    expect(toReportBody({ reportedUserId: "2", reason: "Other", details: "  " })).toEqual({ reported_user_id: 2, reason: "OTHER" });
    expect(toReportBody({ postId: "7", reason: "Spam", details: " Ads " })).toEqual({ post_id: 7, reason: "SPAM", details: "Ads" });
  });
});
