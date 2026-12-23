import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useFocusEffect, useNavigation, useRoute } from "@react-navigation/native";
import type { RouteProp } from "@react-navigation/native";
import type { NativeStackNavigationProp } from "@react-navigation/native-stack";
import { Alert, Pressable, StyleSheet, Text, View } from "react-native";
import { Avatar, Button, Card, Chip, HangingQuote, Page, PageHeader, SectionTitle, Tag } from "../components/DesignSystem";
import { SkeletonCard } from "../components/motion";
import { useJoinActivityApi } from "../joinActivity/JoinActivityContext";
import { getHiddenMemberIds, usePrototypeData, type JoinRequest } from "../prototype/PrototypeData";
import { openTab } from "../navigation/openTab";
import type { RootStackParamList } from "../navigation/types";
import { colors, radii, spacing, touchTarget, typography } from "../theme/tokens";

type Navigation = NativeStackNavigationProp<RootStackParamList>;
type RequestsRoute = RouteProp<RootStackParamList, "Requests">;
type RequestTab = "Incoming" | "Sent";

export default function RequestsScreen() {
  const navigation = useNavigation<Navigation>();
  const { activities, requests, updateRequest, members, blockedIds } = usePrototypeData();
  const route = useRoute<RequestsRoute>();
  const [tab, setTab] = useState<RequestTab>(route.params?.tab ?? "Incoming");
  // A notification can ask for a tab while this screen is already open.
  const params = route.params;
  useEffect(() => {
    if (params?.tab) setTab(params.tab);
  }, [params]);
  // WBS-5.3b: with the API, incoming requests come from the member's own posts.
  const api = useJoinActivityApi();
  const loadIncoming = api?.loadIncoming;
  const loadSent = api?.loadSent;
  const load = tab === "Incoming" ? loadIncoming : loadSent;
  // A notification about one of the member's own posts (e.g. a cancelled match) belongs to Incoming.
  // The own posts are read with the inbox; each notification switches the tab only once.
  const forActivity = params?.activityId;
  const loadIncomingFor = forActivity ? loadIncoming : undefined;
  useEffect(() => {
    loadIncomingFor?.();
  }, [loadIncomingFor, params]);
  const isOwnPost = forActivity !== undefined && api !== null && api.activities[forActivity]?.hostId === api.meId;
  const switchedFor = useRef<typeof params>(undefined);
  useEffect(() => {
    if (!isOwnPost || switchedFor.current === params) return;
    switchedFor.current = params;
    setTab("Incoming");
  }, [isOwnPost, params]);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  // Loads when the screen opens, when the member comes back to it, and when a notification
  // (new params) asks for a tab that is already open.
  useFocusEffect(
    useCallback(() => {
      load?.();
    }, [load, params]),
  );

  const findActivity = (activityId: string) =>
    api ? api.activities[activityId] : activities.find((item) => item.id === activityId);
  const respond = async (requestId: string, accept: boolean) => {
    if (!api) {
      updateRequest(requestId, accept ? "accepted" : "declined");
      if (accept) navigation.navigate("Chat", { requestId });
      return;
    }
    setBusyId(requestId);
    setActionError(null);
    const chatId = api.incoming.requests.find((item) => item.id === requestId)?.chatId;
    const error = await api.respond(requestId, accept);
    setActionError(error);
    setBusyId(null);
    // As in demo mode, accepting opens the chat with the new match.
    if (accept && !error) navigation.navigate("Chat", chatId ? { requestId, chatId } : { requestId });
  };
  /** Runs a request action with the API; its error is shown above the list. */
  const run = async (requestId: string, action: () => Promise<string | null>) => {
    setBusyId(requestId);
    setActionError(null);
    setActionError(await action());
    setBusyId(null);
  };
  const confirmWithdraw = (request: JoinRequest) =>
    Alert.alert("Withdraw your request?", "The host won’t see it any more, and its chat is deleted.", [
      { text: "Keep it", style: "cancel" },
      { text: "Withdraw", style: "destructive", onPress: () => void run(request.id, () => api!.withdraw(request.id)) },
    ]);
  const confirmCancel = (request: JoinRequest, otherName: string) =>
    Alert.alert(
      "Cancel this match?",
      request.direction === "incoming"
        ? `${otherName} is told, and your plan is open for new requests again.`
        : `${otherName} is told, and the plan is open for others again.`,
      [
        { text: "Keep the match", style: "cancel" },
        { text: "Cancel match", style: "destructive", onPress: () => void run(request.id, () => api!.cancelMatch(request)) },
      ],
    );
  const inbox = tab === "Incoming" ? api?.incoming : api?.sent;
  const inboxLoading = inbox !== undefined && inbox.requests.length === 0 && inbox.status !== "ready" && inbox.status !== "error";
  const inboxFailed = inbox !== undefined && inbox.requests.length === 0 && inbox.status === "error";

  const visibleRequests = useMemo(
    () => {
      if (api) return tab === "Incoming" ? api.incoming.requests : api.sent.requests;
      // FR-20: requests from blocked or suspended members are not shown to the post owner.
      const hidden = getHiddenMemberIds(members, blockedIds);
      return requests.filter((request) =>
        tab === "Incoming"
          ? request.direction === "incoming" && !hidden.has(request.requesterId)
          : request.direction === "outgoing",
      );
    },
    [api, blockedIds, members, requests, tab],
  );

  return (
    <Page activeTab="Requests" onTabSelect={(name) => openTab(navigation, name)}>
      <PageHeader title="A little inbox" subtitle="Good things start with hello" />
      <View style={styles.tabs}>
        {(["Incoming", "Sent"] as const).map((name) => (
          <Chip key={name} label={name} selected={tab === name} onPress={() => setTab(name)} />
        ))}
      </View>
      {actionError ? <Text accessibilityRole="alert" style={styles.error}>{actionError}</Text> : null}
      {inboxLoading ? (
        <View>
          <Text style={styles.loadingCopy}>Loading your requests…</Text>
          <SkeletonCard />
          <SkeletonCard />
        </View>
      ) : inboxFailed ? (
        <View style={styles.empty}>
          <Text style={styles.emptyTitle}>We couldn’t load your requests</Text>
          <Text style={styles.emptyCopy}>{inbox?.error}</Text>
          <Button label="Try again" variant="secondary" onPress={() => load?.()} />
        </View>
      ) : visibleRequests.length ? visibleRequests.map((request) => {
        const activity = findActivity(request.activityId);
        const busy = busyId === request.id;
        const isPending = request.status === "pending";
        const isIncoming = request.direction === "incoming";
        return (
          <Card key={request.id} style={styles.requestCard}>
            <View style={styles.requestHeader}>
              <Pressable
                accessibilityRole="button"
                accessibilityLabel={`View ${isIncoming ? request.requester : activity?.host ?? "host"}'s profile`}
                disabled={!isIncoming && !activity}
                onPress={() =>
                  navigation.navigate("MemberProfile", {
                    memberId: isIncoming ? request.requesterId : activity?.hostId ?? "",
                  })
                }
                style={({ pressed }) => [styles.requestIdentity, pressed ? styles.identityPressed : null]}
              >
                <Avatar initials={request.initials} size={46} tone={isIncoming ? "lavender" : "green"} />
                <View style={styles.identityText}>
                  <Text style={styles.name}>{request.requester}</Text>
                  <Text style={styles.when}>
                    {isIncoming ? [request.requesterDepartment, "İTÜ member"].filter(Boolean).join(" · ") : `To ${activity?.host ?? "the host"}`}
                  </Text>
                </View>
              </Pressable>
              <Tag
                label={request.status.toUpperCase()}
                tone={request.status === "accepted" ? "green" : request.status === "declined" || request.status === "cancelled" ? "muted" : "peach"}
              />
            </View>
            <View style={styles.activitySummary}>
              {activity ? (
                <>
                  <Text style={styles.activityLabel}>{activity.category} · {activity.venue}</Text>
                  <Text style={styles.activityTime}>{activity.date} · {activity.time}</Text>
                </>
              ) : (
                // Nothing is made up when the post is unknown.
                <Text style={styles.activityLabel}>Plan details aren’t available</Text>
              )}
            </View>
            <View style={styles.messageRow}>
              <HangingQuote style={styles.message}>{request.message}</HangingQuote>
            </View>
            {isPending && isIncoming ? (
              <View style={styles.actions}>
                <Button
                  label={api ? (busy ? "Accepting…" : "Accept") : "Accept & open chat"}
                  icon="✓"
                  loading={busy}
                  disabled={busyId !== null}
                  onPress={() => void respond(request.id, true)}
                />
                <Button label="Decline" variant="quiet" disabled={busyId !== null} onPress={() => void respond(request.id, false)} />
              </View>
            ) : request.status === "pending" ? (
              <>
                <Text style={styles.waiting}>Waiting for {activity?.host ?? "the host"} to answer.</Text>
                {api ? (
                  <Button
                    label={busy ? "Withdrawing…" : "Withdraw request"}
                    variant="quiet"
                    loading={busy}
                    disabled={busyId !== null}
                    onPress={() => confirmWithdraw(request)}
                  />
                ) : null}
              </>
            ) : request.status === "cancelled" ? (
              <Text style={styles.waiting}>This match was cancelled.</Text>
            ) : request.status === "accepted" && api ? (
              <>
                <Text style={styles.waiting}>You’re matched for this plan.</Text>
                {api.canCancelMatch(request) ? (
                  <Button
                    label={busy ? "Cancelling…" : "Cancel match"}
                    variant="quiet"
                    loading={busy}
                    disabled={busyId !== null}
                    onPress={() => confirmCancel(request, isIncoming ? request.requester : activity?.host ?? "The host")}
                  />
                ) : null}
              </>
            ) : request.status === "accepted" ? (
              <Button label="Open activity chat" variant="secondary" onPress={() => navigation.navigate("Chat", { requestId: request.id })} />
            ) : null}
            {/* With the API every request with a chat opens it (WBS-6.2b): pending and matched chats can be
                written; a declined or cancelled one keeps its history, read-only. */}
            {api && request.chatId ? (
              <Button
                label="Open activity chat"
                variant="secondary"
                onPress={() => navigation.navigate("Chat", { requestId: request.id, chatId: request.chatId })}
              />
            ) : null}
          </Card>
        );
      }) : (
        <View style={styles.empty}>
          <Text style={styles.emptyGlyph}>♡</Text>
          <Text style={styles.emptyTitle}>No {tab.toLowerCase()} requests yet.</Text>
          <Text style={styles.emptyCopy}>When someone reaches out, you’ll find it here.</Text>
        </View>
      )}
      <SectionTitle title="A note on matching" />
      <Text style={styles.footnote}>A match is for one activity only. There are no friend requests or lasting connections.</Text>
    </Page>
  );
}

const styles = StyleSheet.create({
  tabs: { flexDirection: "row", gap: spacing.sm, marginBottom: spacing.lg },
  requestCard: { marginBottom: spacing.md, padding: spacing.lg },
  requestHeader: { flexDirection: "row", alignItems: "center", gap: spacing.md },
  // The avatar and the name open the profile together; the highlight sticks out around them.
  requestIdentity: { flex: 1, flexDirection: "row", alignItems: "center", gap: spacing.md, minHeight: touchTarget, margin: -spacing.xs, padding: spacing.xs, borderRadius: radii.md },
  identityPressed: { backgroundColor: colors.primarySoft },
  identityText: { flex: 1 },
  name: { color: colors.ink, fontSize: typography.body, fontWeight: "700" },
  when: { color: colors.muted, fontSize: typography.caption, marginTop: spacing.xs },
  activitySummary: { padding: spacing.md, backgroundColor: colors.canvas, borderRadius: radii.md, marginTop: spacing.lg },
  activityLabel: { color: colors.ink, fontSize: typography.label, fontWeight: "700" },
  activityTime: { color: colors.muted, fontSize: typography.caption, marginTop: spacing.xs },
  message: { color: colors.ink, fontSize: typography.label, lineHeight: 21 },
  messageRow: { marginVertical: spacing.lg },
  loadingCopy: { color: colors.muted, fontSize: typography.label, marginBottom: spacing.md },
  actions: { gap: spacing.xs },
  waiting: { color: colors.muted, fontSize: typography.caption },
  empty: { alignItems: "center", padding: spacing.xxxl, borderRadius: radii.lg, backgroundColor: colors.surface, borderWidth: 1, borderColor: colors.line },
  emptyGlyph: { color: colors.primary, fontSize: 30, marginBottom: spacing.md },
  emptyTitle: { color: colors.ink, fontSize: typography.heading, fontWeight: "700", textAlign: "center" },
  emptyCopy: { color: colors.muted, fontSize: typography.label, lineHeight: 20, textAlign: "center", marginTop: spacing.sm },
  error: { color: colors.danger, fontSize: typography.label, lineHeight: 20, marginBottom: spacing.md },
  footnote: { color: colors.muted, fontSize: typography.label, lineHeight: 21, marginTop: spacing.sm },
});
