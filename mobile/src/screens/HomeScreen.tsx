import { useCallback, useRef, useState } from "react";
import { useFocusEffect, useNavigation } from "@react-navigation/native";
import type { NativeStackNavigationProp } from "@react-navigation/native-stack";
import { Pressable, StyleSheet, Text, View } from "react-native";
import {
  defaultActivityService,
  toActivityApiError,
  usePostOwner,
  type ActivityService,
} from "../activities/activityService";
import ActivityCard from "../components/ActivityCard";
import { Avatar, BrandMark, Button, Page, SectionTitle, Tag, TextAction } from "../components/DesignSystem";
import { SkeletonCard, Stage } from "../components/motion";
import { useJoinActivityApi } from "../joinActivity/JoinActivityContext";
import { fromOwnActivity, initialsOf } from "../joinActivity/joinActivityService";
import { usePrototypeData, type Activity } from "../prototype/PrototypeData";
import { easedGradient } from "../theme/gradients";
import { colors, radii, spacing, touchTarget, typography } from "../theme/tokens";
import { openTab } from "../navigation/openTab";
import type { RootStackParamList } from "../navigation/types";

type Navigation = NativeStackNavigationProp<RootStackParamList>;

const WEEKDAYS = ["SUNDAY", "MONDAY", "TUESDAY", "WEDNESDAY", "THURSDAY", "FRIDAY", "SATURDAY"];
const MONTHS = [
  "JANUARY", "FEBRUARY", "MARCH", "APRIL", "MAY", "JUNE",
  "JULY", "AUGUST", "SEPTEMBER", "OCTOBER", "NOVEMBER", "DECEMBER",
];

function todayLabel(date: Date): string {
  return `${WEEKDAYS[date.getDay()]}, ${MONTHS[date.getMonth()]} ${date.getDate()}`;
}

type OwnPosts = { items: Activity[]; status: "loading" | "ready" | "error"; error: string | null };

type HomeScreenProps = {
  now?: () => Date;
  /** For tests; the app uses the shared API client. */
  activityService?: ActivityService;
};

export default function HomeScreen({ now = () => new Date(), activityService = defaultActivityService }: HomeScreenProps) {
  const navigation = useNavigation<Navigation>();
  const prototype = usePrototypeData();
  const owner = usePostOwner();
  const joinApi = useJoinActivityApi();
  const [ownPosts, setOwnPosts] = useState<OwnPosts>({ items: [], status: "loading", error: null });

  const nowRef = useRef(now);
  nowRef.current = now;
  const load = useRef(0);
  const loadIncoming = joinApi?.loadIncoming;

  // FR-08: with the API, Home lists the member's own posts, read again each time Home is shown.
  const refresh = useCallback(() => {
    if (!owner) return;
    const current = ++load.current;
    setOwnPosts((posts) => ({ ...posts, status: "loading", error: null }));
    activityService
      .listMine()
      .then((bodies) => {
        if (current !== load.current) return;
        const items = bodies
          .filter((body) => body.status !== "CLOSED")
          .map((body) => fromOwnActivity(body, owner, nowRef.current()));
        setOwnPosts({ items, status: "ready", error: null });
      })
      .catch((error: unknown) => {
        if (current !== load.current) return;
        setOwnPosts((posts) => ({ ...posts, status: "error", error: toActivityApiError(error).message }));
      });
  }, [activityService, owner]);

  useFocusEffect(refresh);
  // Kept apart so that a new inbox loader (e.g. once the profile name arrives) doesn't reload the posts.
  useFocusEffect(
    useCallback(() => {
      loadIncoming?.();
    }, [loadIncoming]),
  );

  const myActivities = owner
    ? ownPosts.items
    : prototype.activities.filter((activity) => activity.host === "You");
  const requests = joinApi && owner ? joinApi.incoming.requests : prototype.requests;
  const pendingRequests = requests.filter(
    (request) => request.direction === "incoming" && request.status === "pending",
  ).length;
  const openPost = (activity: Activity) =>
    owner
      ? navigation.navigate("CreateActivity", { activityId: activity.id })
      : navigation.navigate("ActivityDetail", { activityId: activity.id });

  return (
    <Page
      activeTab="Home"
      onTabSelect={(tab) => openTab(navigation, tab)}
    >
      <View style={styles.topBar}>
        <View style={styles.brand}>
          <BrandMark />
          <View>
            <Text style={styles.brandName}>CampusMatcher</Text>
            <Text style={styles.brandSub}>İTÜ · together on campus</Text>
          </View>
        </View>
        <Pressable
          accessibilityRole="button"
          accessibilityLabel="Open profile"
          hitSlop={spacing.sm}
          onPress={() => navigation.navigate("Profile")}
        >
          <Avatar initials={owner ? initialsOf(owner.name) : "EO"} size={touchTarget} />
        </Pressable>
      </View>

      <View style={styles.greeting}>
        <Text style={styles.overline}>{todayLabel(now())}</Text>
        <Text style={styles.headline}>Make today a little{`\n`}less solo.</Text>
        <Text style={styles.intro}>
          Find your people for the small campus moments.
        </Text>
      </View>

      <Stage order={0} style={styles.hero}>
        <View style={styles.heroDecoration} />
        <Text style={styles.heroEyebrow}>YOUR CAMPUS, YOUR RHYTHM</Text>
        <Text style={styles.heroTitle}>Good things happen{`\n`}when we show up.</Text>
        <Text style={styles.heroCopy}>
          Study, move, or grab a bite with someone going your way.
        </Text>
        <View style={styles.heroActions}>
          <Button
            label="Join Activity"
            icon="↗"
            variant="secondary"
            onPress={() => navigation.navigate("ActivityFeed")}
          />
          <Pressable
            accessibilityRole="button"
            accessibilityLabel="Add Activity"
            onPress={() => navigation.navigate("CreateActivity")}
            style={({ pressed }) => [styles.addButton, pressed ? styles.pressed : null]}
          >
            <Text style={styles.addGlyph}>＋</Text>
          </Pressable>
        </View>
        <View style={styles.heroStamp}>
          <Text style={styles.stampText}>BE{`\n`}THERE</Text>
        </View>
      </Stage>

      <SectionTitle
        title="Your next little plan"
        action={
          <TextAction label="＋ Add one" onPress={() => navigation.navigate("CreateActivity")} />
        }
      />
      {owner && ownPosts.status === "loading" && !ownPosts.items.length ? (
        <View style={styles.loading}>
          <Text style={styles.emptyCopy}>Loading your plans…</Text>
          <SkeletonCard />
        </View>
      ) : owner && ownPosts.status === "error" ? (
        <View style={styles.emptyCard}>
          <Text accessibilityRole="alert" style={styles.errorText}>{ownPosts.error}</Text>
          <Button label="Try again" variant="secondary" onPress={refresh} />
        </View>
      ) : myActivities.length ? (
        myActivities.map((activity) => (
          <ActivityCard key={activity.id} activity={activity} onPress={() => openPost(activity)} />
        ))
      ) : (
        <View style={styles.emptyCard}>
          <Text style={styles.emptyTitle}>Your calendar is open.</Text>
          <Text style={styles.emptyCopy}>Post a plan and invite someone to join.</Text>
          <Button
            label="Add activity"
            onPress={() => navigation.navigate("CreateActivity")}
            icon="＋"
          />
        </View>
      )}

      <SectionTitle
        title="A little heads-up"
        action={
          <TextAction label="See all" onPress={() => navigation.navigate("Requests")} />
        }
      />
      <Pressable
        accessibilityRole="button"
        onPress={() => navigation.navigate("Requests")}
        style={({ pressed }) => [styles.requestCard, pressed ? styles.pressed : null]}
      >
        <View style={styles.requestIcon}><Text style={styles.requestGlyph}>♡</Text></View>
        <View style={styles.requestText}>
          <Text style={styles.requestTitle}>Someone wants to join</Text>
          <Text style={styles.requestCopy}>
            {pendingRequests
              ? `${pendingRequests} ${pendingRequests === 1 ? "request" : "requests"} waiting for you`
              : "You’re all caught up for now"}
          </Text>
        </View>
        {pendingRequests ? <Tag label={`${pendingRequests} NEW`} /> : <Text style={styles.chevron}>›</Text>}
      </Pressable>

      {owner ? null : (
        <View style={styles.demoNote}>
          <Text style={styles.demoNoteText}>
            Prototype preview · Sample activities and profile data
          </Text>
        </View>
      )}
    </Page>
  );
}

const styles = StyleSheet.create({
  topBar: { flexDirection: "row", alignItems: "center", justifyContent: "space-between", paddingTop: spacing.sm },
  brand: { flexDirection: "row", alignItems: "center", gap: spacing.md },
  brandName: { color: colors.ink, fontSize: typography.body, fontWeight: "800" },
  brandSub: { color: colors.muted, fontSize: typography.caption, marginTop: 2 },
  greeting: { marginTop: spacing.xxl, marginBottom: spacing.xl },
  overline: { color: colors.primary, fontSize: typography.caption, fontWeight: "800", letterSpacing: 1.5 },
  headline: { color: colors.ink, fontSize: typography.display, lineHeight: 39, fontWeight: "800", letterSpacing: -1.2, marginTop: spacing.md },
  intro: { color: colors.muted, fontSize: typography.body, lineHeight: 22, marginTop: spacing.md },
  hero: { minHeight: 235, borderRadius: radii.lg, padding: spacing.xl, overflow: "hidden", backgroundColor: colors.primary, backgroundImage: easedGradient(colors.primary, colors.primaryDark) },
  heroDecoration: { position: "absolute", width: 178, height: 178, right: -54, top: -62, borderRadius: 90, backgroundColor: colors.primaryMid },
  heroEyebrow: { color: colors.lime, fontSize: typography.caption, fontWeight: "800", letterSpacing: 1.5 },
  heroTitle: { color: colors.surface, fontSize: 24, lineHeight: 29, fontWeight: "800", letterSpacing: -0.5, marginTop: spacing.md },
  heroCopy: { maxWidth: 235, color: colors.onPrimaryMuted, fontSize: typography.label, lineHeight: 19, marginTop: spacing.sm },
  heroActions: { flexDirection: "row", alignItems: "center", gap: spacing.md, marginTop: spacing.lg },
  addButton: { width: 50, height: 50, borderRadius: 16, alignItems: "center", justifyContent: "center", backgroundColor: colors.lime },
  addGlyph: { color: colors.primaryDark, fontSize: 26, lineHeight: 30, fontWeight: "500" },
  heroStamp: { position: "absolute", right: 24, bottom: 34, width: 68, height: 68, borderWidth: 1, borderColor: colors.primaryLine, borderRadius: 34, alignItems: "center", justifyContent: "center", transform: [{ rotate: "12deg" }] },
  stampText: { color: colors.lime, fontSize: typography.caption, lineHeight: 14, letterSpacing: 0.6, fontWeight: "800", textAlign: "center" },
  pressed: { opacity: 0.82, transform: [{ scale: 0.99 }] },
  emptyCard: { gap: spacing.md, borderRadius: radii.lg, padding: spacing.xl, backgroundColor: colors.surface, borderWidth: 1, borderColor: colors.line },
  emptyTitle: { color: colors.ink, fontSize: typography.heading, fontWeight: "700" },
  emptyCopy: { color: colors.muted, fontSize: typography.label, lineHeight: 20 },
  errorText: { color: colors.danger, fontSize: typography.label, lineHeight: 20 },
  loading: { gap: spacing.md },
  requestCard: { flexDirection: "row", alignItems: "center", gap: spacing.md, borderRadius: radii.lg, borderWidth: 1, borderColor: colors.line, backgroundColor: colors.surface, padding: spacing.lg },
  requestIcon: { width: 42, height: 42, borderRadius: 14, alignItems: "center", justifyContent: "center", backgroundColor: colors.peach },
  requestGlyph: { color: colors.ink, fontSize: 21 },
  requestText: { flex: 1 },
  requestTitle: { color: colors.ink, fontSize: typography.label, fontWeight: "700" },
  requestCopy: { color: colors.muted, fontSize: typography.caption, marginTop: 4 },
  chevron: { color: colors.muted, fontSize: 25 },
  demoNote: { alignItems: "center", paddingVertical: spacing.xl },
  demoNoteText: { color: colors.muted, fontSize: typography.caption },
});
