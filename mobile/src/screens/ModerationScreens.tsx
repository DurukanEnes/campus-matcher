import { useCallback, useEffect, useRef, useState } from "react";
import { useNavigation, useRoute } from "@react-navigation/native";
import type { RouteProp } from "@react-navigation/native";
import type { NativeStackNavigationProp } from "@react-navigation/native-stack";
import { ActivityIndicator, Alert, StyleSheet, Text, View } from "react-native";
import { Avatar, Button, Card, Chip, HangingQuote, Page, PageHeader, SectionTitle, Tag } from "../components/DesignSystem";
import { CURRENT_MEMBER_ID, usePrototypeData } from "../prototype/PrototypeData";
import type { Report } from "../prototype/PrototypeData";
import { openTab } from "../navigation/openTab";
import type { RootStackParamList } from "../navigation/types";
import { useJoinActivityApi } from "../joinActivity/JoinActivityContext";
import { useModerationApi, type ModerationApi } from "../moderation/ModerationContext";
import type {
  AdminReport,
  BlockedMember,
  MemberCard,
  ReportEvidence,
  ReportTab as ApiReportTab,
  SuspensionDuration,
} from "../moderation/moderationService";
import { colors, radii, spacing, typography } from "../theme/tokens";
import { MenuRow } from "./ProfileScreens";

type Navigation = NativeStackNavigationProp<RootStackParamList>;
type MemberRoute = RouteProp<RootStackParamList, "MemberProfile">;

/** UC-11, step 2: shown before a block. */
const BLOCK_EFFECTS =
  "You won’t see each other’s posts, and they can’t send you join requests or messages. " +
  "Pending join requests and a match between you will end, and your chats will be deleted.";

/** Another member's public profile, with the block and report actions (US-12, US-13). */
export function MemberProfileScreen() {
  const api = useModerationApi();
  return api ? <ApiMemberProfileScreen api={api} /> : <DemoMemberProfileScreen />;
}

function DemoMemberProfileScreen() {
  const navigation = useNavigation<Navigation>();
  const route = useRoute<MemberRoute>();
  const { members, blockedIds, blockMember, unblockMember } = usePrototypeData();
  const member = members[route.params.memberId];

  if (!member || member.status === "suspended" || member.id === CURRENT_MEMBER_ID) {
    return (
      <Page showTabs={false}>
        <PageHeader title="Profile unavailable" subtitle="This account can’t be viewed" onBack={() => navigation.goBack()} />
        <Button label="Back to activities" variant="secondary" onPress={() => openTab(navigation, "ActivityFeed")} />
      </Page>
    );
  }

  const isBlocked = blockedIds.includes(member.id);
  const confirmBlock = () =>
    Alert.alert(
      `Block ${member.name}?`,
      BLOCK_EFFECTS,
      [
        { text: "Cancel", style: "cancel" },
        { text: "Block", style: "destructive", onPress: () => blockMember(member.id) },
      ],
    );

  return (
    <Page showTabs={false}>
      <PageHeader title="Member profile" subtitle="Who you might meet" onBack={() => navigation.goBack()} />
      <Card style={styles.profileCard}>
        <Avatar initials={member.initials} size={68} tone="lavender" />
        <Text style={styles.name}>{member.name}</Text>
        <Text style={styles.muted}>{member.department} · İTÜ member</Text>
      </Card>
      {isBlocked ? (
        <Card style={styles.noticeCard}>
          <Text style={styles.cardTitle}>You’ve blocked {member.name}</Text>
          <Text style={styles.muted}>You don’t see each other’s posts, and they can’t contact you.</Text>
        </Card>
      ) : null}
      <SectionTitle title="Safety" />
      <View style={styles.actions}>
        <Button
          label={`Report ${member.name}`}
          variant="secondary"
          onPress={() => navigation.navigate("Report", { memberId: member.id })}
        />
        {isBlocked ? (
          <Button label={`Unblock ${member.name}`} variant="quiet" onPress={() => unblockMember(member.id)} />
        ) : (
          <Button label={`Block ${member.name}`} variant="danger" onPress={confirmBlock} />
        )}
      </View>
      <Text style={styles.footnote}>Reports are private. Blocking is silent: the other member is not told.</Text>
    </Page>
  );
}

/** The member's own block list (FR-20). */
export function SafetyScreen() {
  const api = useModerationApi();
  return api ? <ApiSafetyScreen api={api} /> : <DemoSafetyScreen />;
}

function DemoSafetyScreen() {
  const navigation = useNavigation<Navigation>();
  const { members, blockedIds, unblockMember } = usePrototypeData();
  const blocked = blockedIds.map((id) => members[id]).filter(Boolean);
  return (
    <Page showTabs={false}>
      <PageHeader title="Your safety" subtitle="Feel comfortable showing up" onBack={() => navigation.goBack()} />
      <Text style={styles.intro}>You’re in control of who can see your posts and reach you.</Text>
      <SectionTitle title="Blocked accounts" />
      {blocked.length ? (
        blocked.map((member) => (
          <MenuRow
            key={member.id}
            label={member.name}
            detail="Hidden from your feed and can’t contact you"
            icon="⊘"
            action="Unblock"
            accessibilityLabel={`Unblock ${member.name}`}
            onPress={() => unblockMember(member.id)}
          />
        ))
      ) : (
        <Card style={styles.noticeCard}>
          <Text style={styles.cardTitle}>Your block list is clear.</Text>
          <Text style={styles.muted}>Block someone from their profile to hide each other’s posts and stop contact.</Text>
        </Card>
      )}
      <SectionTitle title="Need a hand?" />
      <Card style={styles.noticeCard}>
        <Text style={styles.cardTitle}>Report something that feels off</Text>
        <Text style={styles.muted}>
          Open the member’s profile or their activity and tap Report. Reports are private and reviewed by an administrator.
        </Text>
      </Card>
    </Page>
  );
}

type ReportTab = "Open" | "Handled";

/** Admin-only report review: dismiss a report or suspend the reported account (US-14). */
export function AdminReportsScreen() {
  const api = useModerationApi();
  return api ? <ApiAdminReportsScreen api={api} /> : <DemoAdminReportsScreen />;
}

function DemoAdminReportsScreen() {
  const navigation = useNavigation<Navigation>();
  const { role, reports, members, activities, dismissReport, suspendMember } = usePrototypeData();
  const [tab, setTab] = useState<ReportTab>("Open");
  const [selectedId, setSelectedId] = useState<string | null>(null);

  if (role !== "admin") {
    return (
      <Page showTabs={false}>
        <PageHeader title="Access refused" subtitle="Administrators only" onBack={() => navigation.goBack()} />
        <Card style={styles.noticeCard}>
          <Text style={styles.cardTitle}>Only administrators can open the report list.</Text>
          <Text style={styles.muted}>If you think something needs review, report it from the member’s profile or activity.</Text>
        </Card>
      </Page>
    );
  }

  const visible = reports.filter((report) => (tab === "Open" ? report.status === "pending" : report.status !== "pending"));
  const selected = visible.find((report) => report.id === selectedId) ?? visible[0];
  const describe = (report: Report) => {
    const activity = report.activityId ? activities.find((item) => item.id === report.activityId) : undefined;
    return {
      member: members[report.reportedMemberId],
      title: activity ? `Activity post · ${activity.venue}` : members[report.reportedMemberId]?.name ?? "Member",
    };
  };

  const confirmSuspend = (report: Report) => {
    const name = members[report.reportedMemberId]?.name ?? "this member";
    Alert.alert(
      `Suspend ${name}?`,
      "They will be signed out, can’t log in again, and their open posts will be hidden from the feed.",
      [
        { text: "Cancel", style: "cancel" },
        { text: "Suspend", style: "destructive", onPress: () => suspendMember(report.id) },
      ],
    );
  };

  return (
    <Page showTabs={false}>
      <PageHeader title="Admin · Reports" subtitle="Review and keep campus safe" onBack={() => navigation.goBack()} />
      <View style={styles.adminNotice}><Text style={styles.adminNoticeText}>ADMIN ROLE ONLY</Text></View>
      <View style={styles.tabs}>
        {(["Open", "Handled"] as const).map((name) => (
          <Chip key={name} label={name} selected={tab === name} onPress={() => setTab(name)} />
        ))}
      </View>
      {visible.length === 0 ? (
        <Card style={styles.noticeCard}>
          <Text style={styles.cardTitle}>{tab === "Open" ? "No open reports." : "No handled reports yet."}</Text>
          <Text style={styles.muted}>{tab === "Open" ? "Nice and quiet on campus." : "Dismissed and resolved reports appear here."}</Text>
        </Card>
      ) : (
        <>
          {visible.map((report) => (
            <MenuRow
              key={report.id}
              label={describe(report).title}
              detail={`${report.reason} · ${report.submitted}`}
              icon={report.activityId ? "▤" : "○"}
              action={selected?.id === report.id ? "Selected" : undefined}
              onPress={() => setSelectedId(report.id)}
            />
          ))}
          {selected ? (
            <>
              <SectionTitle
                title="Report details"
                action={<Tag label={selected.status.toUpperCase()} tone={selected.status === "pending" ? "peach" : "muted"} />}
              />
              <Card style={styles.detailCard}>
                <Text style={styles.cardTitle}>{describe(selected).title}</Text>
                <Text style={styles.muted}>Reported member: {describe(selected).member?.name ?? "Unknown"}</Text>
                <Text style={styles.muted}>Reason: {selected.reason}</Text>
                <Text style={styles.muted}>Reported by {selected.reporter} · {selected.submitted}</Text>
                {selected.details ? (
                  <HangingQuote style={styles.reportBody}>{selected.details}</HangingQuote>
                ) : (
                  <Text style={styles.reportBody}>No description given.</Text>
                )}
                {describe(selected).member?.status === "suspended" ? (
                  <Text style={styles.suspended}>Account suspended</Text>
                ) : null}
              </Card>
              {selected.status === "pending" ? (
                <View style={styles.actions}>
                  <Button label="Dismiss report" variant="secondary" onPress={() => dismissReport(selected.id)} />
                  <Button label="Suspend account" variant="danger" onPress={() => confirmSuspend(selected)} />
                </View>
              ) : null}
            </>
          ) : null}
        </>
      )}
      <Text style={styles.footnote}>Prototype · Actions change sample data on this device only.</Text>
    </Page>
  );
}

// ---- WBS-8.2b: the same screens on the moderation API ---------------------------

type Load<T> = { status: "loading" } | { status: "error"; message: string } | { status: "ready"; data: T };

function LoadingCard({ label }: { label: string }) {
  return (
    <Card style={styles.noticeCard}>
      <ActivityIndicator color={colors.primary} />
      <Text style={styles.muted}>{label}</Text>
    </Card>
  );
}

function ErrorCard({ title, message, onRetry }: { title: string; message: string; onRetry: () => void }) {
  return (
    <Card style={styles.noticeCard}>
      <Text style={styles.cardTitle}>{title}</Text>
      <Text style={styles.muted}>{message}</Text>
      <Button label="Try again" variant="secondary" onPress={onRetry} />
    </Card>
  );
}

function Unavailable({ onBack, onFeed }: { onBack: () => void; onFeed: () => void }) {
  return (
    <Page showTabs={false}>
      <PageHeader title="Profile unavailable" subtitle="This account can’t be viewed" onBack={onBack} />
      <Button label="Back to activities" variant="secondary" onPress={onFeed} />
    </Page>
  );
}

function ApiMemberProfileScreen({ api }: { api: ModerationApi }) {
  const navigation = useNavigation<Navigation>();
  const route = useRoute<MemberRoute>();
  const joinActivity = useJoinActivityApi();
  const memberId = route.params.memberId;
  const isMe = memberId === api.meId;
  const [member, setMember] = useState<Load<MemberCard> | { status: "missing" }>({ status: "loading" });
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);

  const load = useCallback(() => {
    if (isMe) return;
    setMember({ status: "loading" });
    api.service.getMember(memberId).then(
      (data) => setMember({ status: "ready", data }),
      // A missing or suspended member's profile can't be viewed.
      (error: Error & { code?: string }) =>
        setMember(error.code === "NOT_FOUND" ? { status: "missing" } : { status: "error", message: error.message }),
    );
  }, [api.service, isMe, memberId]);
  useEffect(load, [load]);

  const back = () => navigation.goBack();
  const toFeed = () => openTab(navigation, "ActivityFeed");
  if (isMe || member.status === "missing") return <Unavailable onBack={back} onFeed={toFeed} />;
  if (member.status !== "ready") {
    return (
      <Page showTabs={false}>
        <PageHeader title="Member profile" subtitle="Who you might meet" onBack={back} />
        {member.status === "loading" ? (
          <LoadingCard label="Loading the profile…" />
        ) : (
          <ErrorCard title="We couldn’t load this profile" message={member.message} onRetry={load} />
        )}
      </Page>
    );
  }

  const profile = member.data;
  const setBlocked = async (blocked: boolean) => {
    setBusy(true);
    setActionError(null);
    try {
      if (blocked) {
        await api.service.block(profile.id);
        joinActivity?.hideMember(profile.id);
      } else {
        await api.service.unblock(profile.id);
        joinActivity?.refreshFeed();
      }
      setMember({ status: "ready", data: { ...profile, blockedByMe: blocked } });
    } catch (error) {
      setActionError((error as Error).message);
    }
    setBusy(false);
  };
  const confirmBlock = () =>
    Alert.alert(
      `Block ${profile.name}?`,
      BLOCK_EFFECTS,
      [
        { text: "Cancel", style: "cancel" },
        { text: "Block", style: "destructive", onPress: () => void setBlocked(true) },
      ],
    );

  return (
    <Page showTabs={false}>
      <PageHeader title="Member profile" subtitle="Who you might meet" onBack={back} />
      <Card style={styles.profileCard}>
        <Avatar initials={initialsOf(profile.name)} size={68} tone="lavender" />
        <Text style={styles.name}>{profile.name}</Text>
        <Text style={styles.muted}>{profile.department ? `${profile.department} · İTÜ member` : "İTÜ member"}</Text>
      </Card>
      {profile.blockedByMe ? (
        <Card style={styles.noticeCard}>
          <Text style={styles.cardTitle}>You’ve blocked {profile.name}</Text>
          <Text style={styles.muted}>You don’t see each other’s posts, and they can’t contact you.</Text>
        </Card>
      ) : null}
      <SectionTitle title="Safety" />
      {actionError ? <Text accessibilityRole="alert" style={styles.error}>{actionError}</Text> : null}
      <View style={styles.actions}>
        <Button
          label={`Report ${profile.name}`}
          variant="secondary"
          onPress={() => navigation.navigate("Report", { memberId: profile.id })}
        />
        {profile.blockedByMe ? (
          <Button label={`Unblock ${profile.name}`} variant="quiet" disabled={busy} onPress={() => void setBlocked(false)} />
        ) : (
          <Button label={`Block ${profile.name}`} variant="danger" disabled={busy} onPress={confirmBlock} />
        )}
      </View>
      <Text style={styles.footnote}>Reports are private. Blocking is silent: the other member is not told.</Text>
    </Page>
  );
}

function ApiSafetyScreen({ api }: { api: ModerationApi }) {
  const navigation = useNavigation<Navigation>();
  const joinActivity = useJoinActivityApi();
  const [blocked, setBlocked] = useState<Load<BlockedMember[]>>({ status: "loading" });
  const [actionError, setActionError] = useState<string | null>(null);

  const load = useCallback(() => {
    setBlocked({ status: "loading" });
    api.service.listBlocked().then(
      (data) => setBlocked({ status: "ready", data }),
      (error: Error) => setBlocked({ status: "error", message: error.message }),
    );
  }, [api.service]);
  useEffect(load, [load]);

  const unblock = async (member: BlockedMember) => {
    setActionError(null);
    try {
      await api.service.unblock(member.id);
      setBlocked((current) =>
        current.status === "ready" ? { status: "ready", data: current.data.filter((item) => item.id !== member.id) } : current,
      );
      joinActivity?.refreshFeed();
    } catch (error) {
      setActionError((error as Error).message);
    }
  };

  return (
    <Page showTabs={false}>
      <PageHeader title="Your safety" subtitle="Feel comfortable showing up" onBack={() => navigation.goBack()} />
      <Text style={styles.intro}>You’re in control of who can see your posts and reach you.</Text>
      <SectionTitle title="Blocked accounts" />
      {actionError ? <Text accessibilityRole="alert" style={styles.error}>{actionError}</Text> : null}
      {blocked.status === "loading" ? (
        <LoadingCard label="Loading your block list…" />
      ) : blocked.status === "error" ? (
        <ErrorCard title="We couldn’t load your block list" message={blocked.message} onRetry={load} />
      ) : blocked.data.length ? (
        blocked.data.map((member) => (
          <MenuRow
            key={member.id}
            label={member.name}
            detail="Hidden from your feed and can’t contact you"
            icon="⊘"
            action="Unblock"
            accessibilityLabel={`Unblock ${member.name}`}
            onPress={() => void unblock(member)}
          />
        ))
      ) : (
        <Card style={styles.noticeCard}>
          <Text style={styles.cardTitle}>Your block list is clear.</Text>
          <Text style={styles.muted}>Block someone from their profile to hide each other’s posts and stop contact.</Text>
        </Card>
      )}
      <SectionTitle title="Need a hand?" />
      <Card style={styles.noticeCard}>
        <Text style={styles.cardTitle}>Report something that feels off</Text>
        <Text style={styles.muted}>
          Open the member’s profile or their activity and tap Report. Reports are private and reviewed by an administrator.
        </Text>
      </Card>
    </Page>
  );
}

const suspensionChoices: { label: string; inSentence: string; duration: SuspensionDuration }[] = [
  { label: "1 day", inSentence: "for 1 day", duration: "1_DAY" },
  { label: "7 days", inSentence: "for 7 days", duration: "7_DAYS" },
  { label: "Permanently", inSentence: "permanently", duration: "PERMANENT" },
];

/**
 * What an administrator can do with an open report. The duration is picked on the screen
 * because an Android alert shows at most three buttons.
 */
function ReportActions({
  report,
  busy,
  onDismiss,
  onSuspend,
}: {
  report: AdminReport;
  busy: boolean;
  onDismiss: () => void;
  onSuspend: (duration: SuspensionDuration) => void;
}) {
  const [choice, setChoice] = useState(suspensionChoices[0]);
  if (!report.reportedMemberId) {
    return (
      <View style={styles.actions}>
        <Text style={styles.muted}>This member deleted their account, so there is no account to suspend.</Text>
        <Button label="Dismiss report" variant="secondary" disabled={busy} onPress={onDismiss} />
      </View>
    );
  }
  const confirmSuspend = () =>
    Alert.alert(
      `Suspend ${report.reportedMember} ${choice.inSentence}?`,
      choice.duration === "PERMANENT"
        ? "They will be signed out, can’t log in again, and their open posts will be hidden from the feed."
        : "They will be signed out, can’t log in until the suspension ends, and their open posts will be hidden from the feed.",
      [
        { text: "Cancel", style: "cancel" },
        { text: "Suspend", style: "destructive", onPress: () => onSuspend(choice.duration) },
      ],
    );

  return (
    <View style={styles.actions}>
      <Button label="Dismiss report" variant="secondary" disabled={busy} onPress={onDismiss} />
      <SectionTitle title="Suspend for" />
      <View style={styles.durations}>
        {suspensionChoices.map((item) => (
          <Chip
            key={item.duration}
            label={item.label}
            selected={item.duration === choice.duration}
            onPress={() => setChoice(item)}
          />
        ))}
      </View>
      <Button label="Suspend account" variant="danger" disabled={busy} onPress={confirmSuspend} />
    </View>
  );
}

/** FR-29: what the report saved when it was submitted, read for the selected report. */
function ReportEvidenceSection({ api, report }: { api: ModerationApi; report: AdminReport }) {
  const [evidence, setEvidence] = useState<Load<ReportEvidence | null>>({ status: "loading" });
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    let active = true;
    setEvidence({ status: "loading" });
    api.service.getEvidence(report.id).then(
      (data) => active && setEvidence({ status: "ready", data }),
      (error: Error) => active && setEvidence({ status: "error", message: error.message }),
    );
    return () => {
      active = false;
    };
  }, [api.service, report.id, attempt]);

  if (evidence.status === "loading") return <LoadingCard label="Loading the evidence…" />;
  if (evidence.status === "error") {
    return <ErrorCard title="We couldn’t load the evidence" message={evidence.message} onRetry={() => setAttempt((n) => n + 1)} />;
  }
  const saved = evidence.data;
  if (!saved) {
    return (
      <Card style={styles.noticeCard}>
        <Text style={styles.muted}>
          {report.status === "pending"
            ? "No evidence is kept for this report any more: evidence is deleted 7 days after a report."
            : "The evidence was deleted when the report was handled."}
        </Text>
      </Card>
    );
  }
  return (
    <Card style={styles.detailCard}>
      <Text style={styles.cardTitle}>Saved when the report was sent</Text>
      {saved.post ? (
        <>
          <Text style={styles.evidenceLabel}>POST</Text>
          <Text style={styles.muted}>{saved.post.title}</Text>
          <Text style={styles.muted}>{saved.post.when}</Text>
          {saved.post.note ? <HangingQuote style={styles.muted}>{saved.post.note}</HangingQuote> : null}
        </>
      ) : null}
      <Text style={styles.evidenceLabel}>PROFILE</Text>
      <Text style={styles.muted}>{[saved.profile.name, saved.profile.department].filter(Boolean).join(" · ")}</Text>
      {saved.profile.interests.length ? <Text style={styles.muted}>Interests: {saved.profile.interests.join(", ")}</Text> : null}
      <Text style={styles.evidenceLabel}>MESSAGES</Text>
      {saved.messages.length ? (
        saved.messages.map((message) => (
          <Text key={message.id} style={message.byReportedMember ? styles.reportBody : styles.muted}>
            {message.from}{message.sent ? ` · ${message.sent}` : ""}: {message.text}
          </Text>
        ))
      ) : (
        <Text style={styles.muted}>No messages between them.</Text>
      )}
    </Card>
  );
}

function ApiAdminReportsScreen({ api }: { api: ModerationApi }) {
  const navigation = useNavigation<Navigation>();
  const [tab, setTab] = useState<ReportTab>("Open");
  const [reports, setReports] = useState<Load<AdminReport[]>>({ status: "loading" });
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);
  const apiTab: ApiReportTab = tab === "Open" ? "open" : "handled";

  // Only the newest load may fill the list: a slow answer for the other tab is dropped.
  const newestLoad = useRef(0);
  const load = useCallback(() => {
    if (!api.isAdmin) return;
    const current = ++newestLoad.current;
    setReports({ status: "loading" });
    api.service.listReports(apiTab).then(
      (data) => {
        if (current === newestLoad.current) setReports({ status: "ready", data });
      },
      (error: Error) => {
        if (current === newestLoad.current) setReports({ status: "error", message: error.message });
      },
    );
  }, [api.isAdmin, api.service, apiTab]);
  // An action that ends after a tab switch must reload the tab that is open by then.
  const loadOpenTab = useRef(load);
  useEffect(() => {
    loadOpenTab.current = load;
    load();
  }, [load]);

  if (!api.isAdmin) {
    return (
      <Page showTabs={false}>
        <PageHeader title="Access refused" subtitle="Administrators only" onBack={() => navigation.goBack()} />
        <Card style={styles.noticeCard}>
          <Text style={styles.cardTitle}>Only administrators can open the report list.</Text>
          <Text style={styles.muted}>If you think something needs review, report it from the member’s profile or activity.</Text>
        </Card>
      </Page>
    );
  }

  const act = async (action: () => Promise<void>) => {
    setBusy(true);
    setActionError(null);
    try {
      await action();
    } catch (error) {
      setActionError((error as Error).message);
    }
    setBusy(false);
    loadOpenTab.current();
  };
  const confirmLift = (memberId: string, name: string) =>
    Alert.alert(
      `Lift the suspension of ${name}?`,
      "They can log in again at once. Posts and requests deleted by the suspension don’t come back.",
      [
        { text: "Cancel", style: "cancel" },
        { text: "Lift", onPress: () => void act(() => api.service.liftSuspension(memberId)) },
      ],
    );

  const visible = reports.status === "ready" ? reports.data : [];
  const selected = visible.find((report) => report.id === selectedId) ?? visible[0];

  return (
    <Page showTabs={false}>
      <PageHeader title="Admin · Reports" subtitle="Review and keep campus safe" onBack={() => navigation.goBack()} />
      <View style={styles.adminNotice}><Text style={styles.adminNoticeText}>ADMIN ROLE ONLY</Text></View>
      <View style={styles.tabs}>
        {(["Open", "Handled"] as const).map((name) => (
          <Chip key={name} label={name} selected={tab === name} onPress={() => setTab(name)} />
        ))}
      </View>
      {actionError ? <Text accessibilityRole="alert" style={styles.error}>{actionError}</Text> : null}
      {reports.status === "loading" ? (
        <LoadingCard label="Loading reports…" />
      ) : reports.status === "error" ? (
        <ErrorCard title="We couldn’t load the reports" message={reports.message} onRetry={load} />
      ) : visible.length === 0 ? (
        <Card style={styles.noticeCard}>
          <Text style={styles.cardTitle}>{tab === "Open" ? "No open reports." : "No handled reports yet."}</Text>
          <Text style={styles.muted}>{tab === "Open" ? "Nice and quiet on campus." : "Dismissed and resolved reports appear here."}</Text>
        </Card>
      ) : (
        <>
          {visible.map((report) => (
            <MenuRow
              key={report.id}
              label={report.title}
              detail={`${report.reason} · ${report.submitted}`}
              icon={report.isPostReport ? "▤" : "○"}
              action={selected?.id === report.id ? "Selected" : undefined}
              onPress={() => setSelectedId(report.id)}
            />
          ))}
          {selected ? (
            <>
              <SectionTitle
                title="Report details"
                action={<Tag label={selected.status.toUpperCase()} tone={selected.status === "pending" ? "peach" : "muted"} />}
              />
              <Card style={styles.detailCard}>
                <Text style={styles.cardTitle}>{selected.title}</Text>
                <Text style={styles.muted}>Reported member: {selected.reportedMember}</Text>
                <Text style={styles.muted}>Reason: {selected.reason}</Text>
                <Text style={styles.muted}>Reported by {selected.reporter} · {selected.submitted}</Text>
                {selected.earlierReportCount > 0 ? (
                  <Text style={styles.muted}>
                    {selected.earlierReportCount} other {selected.earlierReportCount === 1 ? "report" : "reports"} about this member
                  </Text>
                ) : null}
                {selected.details ? (
                  <HangingQuote style={styles.reportBody}>{selected.details}</HangingQuote>
                ) : (
                  <Text style={styles.reportBody}>No description given.</Text>
                )}
                {selected.reportedMemberSuspended ? <Text style={styles.suspended}>Account suspended</Text> : null}
                {selected.suspension ? <Text style={styles.muted}>{selected.suspension}</Text> : null}
              </Card>
              {selected.reportedMemberSuspended && selected.reportedMemberId ? (
                <Button
                  label="Lift suspension"
                  variant="secondary"
                  disabled={busy}
                  onPress={() => confirmLift(selected.reportedMemberId!, selected.reportedMember)}
                />
              ) : null}
              <SectionTitle title="Evidence" />
              <ReportEvidenceSection key={selected.id} api={api} report={selected} />
              {selected.status === "pending" ? (
                <ReportActions
                  key={selected.id}
                  report={selected}
                  busy={busy}
                  onDismiss={() => void act(() => api.service.dismissReport(selected.id))}
                  onSuspend={(duration) => void act(() => api.service.suspendFromReport(selected.id, duration))}
                />
              ) : null}
            </>
          ) : null}
        </>
      )}
    </Page>
  );
}

function initialsOf(name: string) {
  return name.trim().split(/\s+/).map((part) => part[0]).join("").slice(0, 2).toLocaleUpperCase("tr") || "İT";
}

const styles = StyleSheet.create({
  profileCard: { alignItems: "center", paddingVertical: spacing.xl, gap: spacing.sm },
  name: { color: colors.ink, fontSize: typography.heading, fontWeight: "800", marginTop: spacing.sm },
  muted: { color: colors.muted, fontSize: typography.label, lineHeight: 20 },
  intro: { color: colors.muted, fontSize: typography.body, lineHeight: 22 },
  noticeCard: { gap: spacing.sm, borderRadius: radii.lg, marginTop: spacing.md },
  detailCard: { gap: spacing.xs },
  cardTitle: { color: colors.ink, fontSize: typography.label, fontWeight: "700" },
  actions: { gap: spacing.sm, marginTop: spacing.lg },
  tabs: { flexDirection: "row", gap: spacing.sm, marginVertical: spacing.lg },
  evidenceLabel: { color: colors.primary, fontSize: typography.caption, fontWeight: "800", letterSpacing: 1.2, marginTop: spacing.sm },
  durations: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm },
  adminNotice: { padding: spacing.md, borderRadius: radii.md, backgroundColor: colors.lavender, alignItems: "center" },
  adminNoticeText: { color: colors.ink, fontSize: typography.caption, fontWeight: "800", letterSpacing: 1.2 },
  reportBody: { color: colors.ink, fontSize: typography.label, lineHeight: 20, marginTop: spacing.sm },
  suspended: { color: colors.danger, fontSize: typography.label, fontWeight: "700", marginTop: spacing.sm },
  error: { color: colors.danger, fontSize: typography.label, lineHeight: 20, marginTop: spacing.sm },
  footnote: { color: colors.muted, fontSize: typography.caption, textAlign: "center", lineHeight: 17, paddingTop: spacing.lg },
});
