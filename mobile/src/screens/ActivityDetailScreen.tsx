import { useEffect, useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from "react-native";
import { useNavigation, useRoute } from "@react-navigation/native";
import type { RouteProp } from "@react-navigation/native";
import type { NativeStackNavigationProp } from "@react-navigation/native-stack";
import { useUrgency } from "../components/ActivityCard";
import { Avatar, Button, Card, Field, Page, PageHeader, Tag } from "../components/DesignSystem";
import { useJoinActivityApi, type JoinActivityApi } from "../joinActivity/JoinActivityContext";
import { CURRENT_MEMBER_ID, checkJoinRequest, usePrototypeData } from "../prototype/PrototypeData";
import type { Activity, SendRequestResult } from "../prototype/PrototypeData";
import { openTab } from "../navigation/openTab";
import type { RootStackParamList } from "../navigation/types";
import { colors, radii, spacing, typography } from "../theme/tokens";

type Navigation = NativeStackNavigationProp<RootStackParamList>;
type DetailRoute = RouteProp<RootStackParamList, "ActivityDetail">;

export default function ActivityDetailScreen() {
  const navigation = useNavigation<Navigation>();
  const route = useRoute<DetailRoute>();
  const { activities, requests, sendRequest, blockedIds, members } = usePrototypeData();
  const api = useJoinActivityApi();
  const [message, setMessage] = useState("Hi! I’d love to join you.");
  const [sending, setSending] = useState(false);
  const [sendError, setSendError] = useState<string | null>(null);
  const activityId = route.params.activityId;
  const activity = api ? api.activities[activityId] : activities.find((item) => item.id === activityId);

  // A post that isn't in the feed can still be one of the member's own posts.
  const [lookedUp, setLookedUp] = useState(false);
  const loadActivity = api?.loadActivity;
  const needsLookup = Boolean(loadActivity) && !activity && !lookedUp;
  useEffect(() => {
    if (!needsLookup || !loadActivity) return;
    let active = true;
    loadActivity(activityId).finally(() => {
      if (active) setLookedUp(true);
    });
    return () => {
      active = false;
    };
  }, [activityId, loadActivity, needsLookup]);

  // Requests sent before the app was opened decide whether this post can be requested.
  const loadSent = api?.loadSent;
  useEffect(() => {
    loadSent?.();
  }, [loadSent]);

  if (needsLookup) {
    return (
      <Page showTabs={false}>
        <PageHeader title="A plan worth joining" subtitle="Activity details" onBack={() => navigation.goBack()} />
        <View style={styles.loading}>
          <ActivityIndicator color={colors.primary} />
          <Text style={styles.stateBody}>Loading the plan…</Text>
        </View>
      </Page>
    );
  }

  if (!activity || (!api && members[activity.hostId]?.status === "suspended")) {
    return (
      <Page showTabs={false}>
        <PageHeader title="Plan not found" subtitle="It may have ended or been removed" onBack={() => navigation.goBack()} />
        <Button label="Back to activities" onPress={() => openTab(navigation, "ActivityFeed")} />
      </Page>
    );
  }

  const requestState = api
    ? apiRequestState(api, activity)
    : checkJoinRequest(activities, requests, activity.id, { blockedIds, members });
  const canOpenHost = activity.hostId !== (api ? api.meId : CURRENT_MEMBER_ID);
  const hostDepartment = api ? "" : members[activity.hostId]?.department ?? "";

  const request = async () => {
    if (!api) {
      if (sendRequest(activity.id, message.trim()) === "sent") {
        navigation.navigate("Requests", { tab: "Sent" });
      }
      return;
    }
    setSending(true);
    setSendError(null);
    const outcome = await api.sendRequest(activity.id, message);
    setSending(false);
    if (outcome.error) setSendError(outcome.error);
    else if (outcome.result === "sent") navigation.navigate("Requests", { tab: "Sent" });
  };

  return (
    <Page showTabs={false} avoidKeyboard>
      <PageHeader title="A plan worth joining" subtitle="Activity details" onBack={() => navigation.goBack()} />
      <Card style={styles.hero}>
        <View style={styles.heroTop}>
          <Tag label={activity.category.toUpperCase()} />
          <Text style={styles.sparkle}>✳</Text>
        </View>
        <Text style={styles.title}>{activity.venue}</Text>
        <Text style={styles.date}>{activity.date} · {activity.time}</Text>
        <Urgency activity={activity} />
        <View style={styles.divider} />
        <Pressable
          accessibilityRole="button"
          accessibilityLabel={`View ${activity.host}'s profile`}
          disabled={!canOpenHost}
          onPress={() => navigation.navigate("MemberProfile", { memberId: activity.hostId })}
          style={({ pressed }) => [styles.hostRow, pressed ? styles.hostPressed : null]}
        >
          <Avatar initials={activity.initials} size={44} tone="peach" />
          <View style={styles.hostText}>
            <Text style={styles.hostName}>{activity.host}</Text>
            <Text style={styles.hostSubtitle}>{hostDepartment ? `${hostDepartment} · İTÜ member` : "İTÜ member"}</Text>
          </View>
          {canOpenHost ? <Text style={styles.hostChevron}>›</Text> : null}
        </Pressable>
      </Card>

      <Text style={styles.sectionLabel}>THE PLAN</Text>
      <Text style={styles.note}>{activity.note || "A relaxed campus hangout. Come as you are."}</Text>

      {requestState === "sent" ? (
        <>
          <View style={styles.messageHeader}>
            <Text style={styles.sectionLabel}>SAY HELLO</Text>
            <Text style={styles.optional}>This starts your activity chat</Text>
          </View>
          <Card style={styles.messageCard}>
            <Text style={styles.messageLabel}>Your join request message</Text>
            <Field
              label="Message"
              value={message}
              onChangeText={setMessage}
              placeholder="Say hello…"
              multiline
              maxLength={1000}
            />
          </Card>
          <View style={styles.actions}>
            {sendError ? <Text accessibilityRole="alert" style={styles.error}>{sendError}</Text> : null}
            <Button
              label={sending ? "Sending…" : "Send join request"}
              icon="↗"
              onPress={() => void request()}
              loading={sending}
              disabled={!message.trim()}
            />
          </View>
        </>
      ) : (
        <Card style={styles.stateCard}>
          <Text style={styles.stateTitle}>{stateCopy[requestState].title}</Text>
          <Text style={styles.stateBody}>{stateCopy[requestState].body}</Text>
          {requestState === "own-post" ? (
            <Button label="See requests for your plans" variant="secondary" onPress={() => navigation.navigate("Requests", { tab: "Incoming" })} />
          ) : requestState === "blocked" ? (
            <Button label="Manage blocked accounts" variant="secondary" onPress={() => navigation.navigate("Safety")} />
          ) : requestState === "duplicate" ? (
            <Button label="View your sent requests" variant="secondary" onPress={() => navigation.navigate("Requests", { tab: "Sent" })} />
          ) : (
            <Button label="Back to activities" variant="secondary" onPress={() => openTab(navigation, "ActivityFeed")} />
          )}
        </Card>
      )}
      {requestState !== "own-post" ? (
        <Button
          label="Report this plan"
          variant="quiet"
          onPress={() => navigation.navigate("Report", { activityId: activity.id })}
        />
      ) : null}
      <Text style={styles.footnote}>No GPS or maps. You’ll agree on an exact meeting point in chat.</Text>
    </Page>
  );
}

function Urgency({ activity }: { activity: Activity }) {
  const words = useUrgency(activity);
  return words ? <Text style={styles.urgency}>{words}</Text> : null;
}

/** FR-13 with the API: the server has the final word, so a refused request is remembered per post. */
function apiRequestState(api: JoinActivityApi, activity: Activity): SendRequestResult {
  if (activity.hostId === api.meId) return "own-post";
  const outcome = api.outcomes[activity.id];
  if (outcome) return outcome;
  if (activity.status !== "open") return "closed";
  const mine = api.sent.requests.filter((request) => request.activityId === activity.id);
  if (mine.some((request) => request.status === "accepted")) return "closed";
  // Only a pending request blocks a new one; after a decline or a cancelled match the member can ask again.
  return mine.some((request) => request.status === "pending") ? "duplicate" : "sent";
}

const stateCopy: Record<Exclude<SendRequestResult, "sent">, { title: string; body: string }> = {
  "own-post": { title: "This is your plan", body: "Requests from other members will appear in your inbox." },
  duplicate: { title: "Request sent", body: "You already asked to join. The host will accept or decline soon." },
  blocked: { title: "You blocked this member", body: "You can't send requests to members you've blocked. Unblock them to join." },
  closed: { title: "This plan is no longer open", body: "The host has found a companion, or the plan has already ended." },
  "not-found": { title: "Plan not found", body: "It may have ended or been removed." },
};

const styles = StyleSheet.create({
  hero: { borderRadius: radii.lg, padding: spacing.xl },
  heroTop: { flexDirection: "row", alignItems: "center", justifyContent: "space-between" },
  sparkle: { color: colors.primary, fontSize: 24 },
  title: { color: colors.ink, fontSize: typography.title, fontWeight: "800", marginTop: spacing.xl },
  date: { color: colors.primary, fontSize: typography.label, fontWeight: "600", marginTop: spacing.sm },
  urgency: { color: colors.ink, fontSize: typography.label, fontWeight: "700", marginTop: spacing.xs },
  divider: { height: 1, backgroundColor: colors.line, marginVertical: spacing.lg },
  hostRow: { flexDirection: "row", alignItems: "center", gap: spacing.md, margin: -spacing.sm, padding: spacing.sm, borderRadius: radii.md },
  hostPressed: { backgroundColor: colors.primarySoft },
  hostText: { flex: 1 },
  hostChevron: { color: colors.muted, fontSize: 24 },
  hostName: { color: colors.ink, fontSize: typography.label, fontWeight: "700" },
  hostSubtitle: { color: colors.muted, fontSize: typography.caption, marginTop: spacing.xs },
  sectionLabel: { color: colors.primary, fontSize: typography.caption, fontWeight: "800", letterSpacing: 1.3, marginTop: spacing.xl },
  note: { color: colors.ink, fontSize: typography.body, lineHeight: 23, marginTop: spacing.sm },
  messageHeader: { flexDirection: "row", flexWrap: "wrap", justifyContent: "space-between", alignItems: "center" },
  optional: { color: colors.muted, fontSize: typography.caption, marginTop: spacing.xl },
  messageCard: { marginTop: spacing.md },
  messageLabel: { color: colors.muted, fontSize: typography.caption },
  actions: { gap: spacing.sm, marginTop: spacing.lg },
  stateCard: { gap: spacing.sm, marginTop: spacing.xl },
  stateTitle: { color: colors.ink, fontSize: typography.body, fontWeight: "700" },
  stateBody: { color: colors.muted, fontSize: typography.label, lineHeight: 20, marginBottom: spacing.sm },
  loading: { alignItems: "center", gap: spacing.md, paddingVertical: spacing.xxxl },
  error: { color: colors.danger, fontSize: typography.label, lineHeight: 20 },
  footnote: { color: colors.muted, fontSize: typography.caption, textAlign: "center", lineHeight: 17, marginTop: spacing.md },
});
