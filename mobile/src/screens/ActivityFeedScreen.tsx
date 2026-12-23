import { useCallback, useEffect, useMemo, useState } from "react";
import { useFocusEffect, useNavigation } from "@react-navigation/native";
import type { NativeStackNavigationProp } from "@react-navigation/native-stack";
import { StyleSheet, Text, TextInput, View } from "react-native";
import ActivityCard from "../components/ActivityCard";
import { Button, Chip, Page, PageHeader, SectionTitle, TextAction } from "../components/DesignSystem";
import { SkeletonCard } from "../components/motion";
import { useJoinActivityApi } from "../joinActivity/JoinActivityContext";
import { feedQuery } from "../joinActivity/joinActivityService";
import { CURRENT_MEMBER_ID, getHiddenMemberIds, usePrototypeData } from "../prototype/PrototypeData";
import type { Activity, ActivityCategory } from "../prototype/PrototypeData";
import { openTab } from "../navigation/openTab";
import type { RootStackParamList } from "../navigation/types";
import { colors, radii, spacing, typography } from "../theme/tokens";

type Navigation = NativeStackNavigationProp<RootStackParamList>;
export type CategoryFilter = "All" | ActivityCategory;
export type HourFilter = "Any time" | "Before 12:00" | "12:00–15:00" | "15:00–18:00" | "After 18:00";
export type FeedFilters = { category: CategoryFilter; hour: HourFilter; venue: string };

const categories: CategoryFilter[] = ["All", "Library", "Gym", "Cafeteria"];
const hourFilters: HourFilter[] = ["Any time", "Before 12:00", "12:00–15:00", "15:00–18:00", "After 18:00"];
const hourRanges: Record<Exclude<HourFilter, "Any time">, [number, number]> = {
  "Before 12:00": [0, 12],
  "12:00–15:00": [12, 15],
  "15:00–18:00": [15, 18],
  "After 18:00": [18, 24],
};
const defaultFilters: FeedFilters = { category: "All", hour: "Any time", venue: "" };

/** Search form of a name: ignores case and accents, so "inan" finds "İnan" and "kutuphane" finds "Kütüphane". */
function searchable(text: string): string {
  return text.normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/ı/g, "i").toLowerCase();
}

/** Start hour of a "HH:MM–HH:MM" time window. */
export function startHour(time: string): number {
  return Number(time.split("–")[0]?.split(":")[0]);
}

/**
 * Feed rules from FR-10 to FR-12: only other members' open posts, filtered by category,
 * start hour, and venue; the filters can be combined. Order is kept (newest first).
 * Posts of blocked (FR-20) and suspended (FR-23) members are never shown.
 */
export function filterFeed(
  activities: Activity[],
  filters: FeedFilters,
  hiddenHostIds: ReadonlySet<string> = new Set(),
): Activity[] {
  const venue = searchable(filters.venue.trim());
  return activities.filter((activity) => {
    if (activity.status !== "open" || activity.hostId === CURRENT_MEMBER_ID) return false;
    if (hiddenHostIds.has(activity.hostId)) return false;
    if (filters.category !== "All" && activity.category !== filters.category) return false;
    if (filters.hour !== "Any time") {
      const [from, to] = hourRanges[filters.hour];
      const hour = startHour(activity.time);
      if (!(hour >= from && hour < to)) return false;
    }
    return searchable(activity.venue).includes(venue);
  });
}

export default function ActivityFeedScreen() {
  const navigation = useNavigation<Navigation>();
  const { activities, members, blockedIds } = usePrototypeData();
  // WBS-5.3b: with the API, category and hour are filtered by the server; the
  // venue search runs on the loaded posts.
  const api = useJoinActivityApi();
  const loadFeed = api?.loadFeed;
  const [filters, setFilters] = useState<FeedFilters>(defaultFilters);
  const update = (patch: Partial<FeedFilters>) => setFilters((current) => ({ ...current, ...patch }));
  const query = useMemo(
    () => feedQuery({ category: filters.category, hour: filters.hour === "Any time" ? null : hourRanges[filters.hour] }),
    [filters.category, filters.hour],
  );
  // Also when the member comes back to the feed, so new and closed posts are up to date.
  useFocusEffect(
    useCallback(() => {
      loadFeed?.(query);
    }, [loadFeed, query]),
  );
  const visibleActivities = useMemo(
    () =>
      api
        ? filterFeed(api.feed.items, filters)
        : filterFeed(activities, filters, getHiddenMemberIds(members, blockedIds)),
    [activities, api, blockedIds, filters, members],
  );
  const feed = api?.feed;
  const firstLoad = feed !== undefined && feed.items.length === 0 && (feed.status === "loading" || feed.status === "idle");
  const loadFailed = feed !== undefined && feed.items.length === 0 && feed.status === "error";
  // The venue search runs on the loaded posts, so keep loading pages until one matches.
  const searching =
    feed !== undefined && filters.venue.trim() !== "" && visibleActivities.length === 0 && feed.hasMore && feed.error === null;
  const loadMoreFeed = api?.loadMoreFeed;
  const loadNextPage = searching && feed.status === "ready" && !feed.loadingMore;
  useEffect(() => {
    if (loadNextPage) loadMoreFeed?.();
  }, [loadMoreFeed, loadNextPage]);
  const [searchFocused, setSearchFocused] = useState(false);
  const hasFilters = filters.category !== "All" || filters.hour !== "Any time" || filters.venue.trim() !== "";

  return (
    <Page activeTab="ActivityFeed" onTabSelect={(tab) => openTab(navigation, tab)}>
      <PageHeader title="Find your people" subtitle="Open plans around campus" />
      <View style={[styles.searchBox, searchFocused ? styles.searchFocused : null]}>
        <Text style={styles.searchIcon}>⌕</Text>
        <TextInput
          onBlur={() => setSearchFocused(false)}
          onFocus={() => setSearchFocused(true)}
          accessibilityLabel="Search campus venues"
          onChangeText={(venue) => update({ venue })}
          placeholder="Search a campus venue"
          placeholderTextColor={colors.muted}
          style={styles.searchInput}
          value={filters.venue}
        />
      </View>

      <SectionTitle title="What are you in the mood for?" />
      <View style={styles.chips}>
        {categories.map((item) => (
          <Chip key={item} label={item} selected={filters.category === item} onPress={() => update({ category: item })} />
        ))}
      </View>

      <SectionTitle title="Start time" />
      <View style={styles.chips}>
        {hourFilters.map((item) => (
          <Chip key={item} label={item} selected={filters.hour === item} onPress={() => update({ hour: item })} />
        ))}
      </View>

      <SectionTitle
        title="Open activities"
        action={
          <View style={styles.resultMeta}>
            <Text style={styles.count}>{visibleActivities.length} {visibleActivities.length === 1 ? "plan" : "plans"}</Text>
            {hasFilters && visibleActivities.length > 0 ? (
              <TextAction label="Clear" onPress={() => setFilters(defaultFilters)} />
            ) : null}
          </View>
        }
      />
      {firstLoad || searching ? (
        <View>
          <Text style={styles.loadingCopy}>Loading open plans…</Text>
          <SkeletonCard />
          <SkeletonCard />
          <SkeletonCard />
        </View>
      ) : loadFailed ? (
        <View style={styles.empty}>
          <Text style={styles.emptyTitle}>We couldn’t load the plans</Text>
          <Text style={styles.emptyCopy}>{feed?.error}</Text>
          <TextAction label="Try again" onPress={() => loadFeed?.(query)} />
        </View>
      ) : visibleActivities.length ? visibleActivities.map((activity) => (
        <ActivityCard
          key={activity.id}
          activity={activity}
          onPress={() => navigation.navigate("ActivityDetail", { activityId: activity.id })}
        />
      )) : (
        <View style={styles.empty}>
          <Text style={styles.emptyGlyph}>⌕</Text>
          <Text style={styles.emptyTitle}>No plans match just yet.</Text>
          <Text style={styles.emptyCopy}>Try another category, time, or campus venue.</Text>
          <TextAction label="Clear filters" onPress={() => setFilters(defaultFilters)} />
        </View>
      )}
      {feed && feed.items.length > 0 && feed.error ? <Text style={styles.feedError}>{feed.error}</Text> : null}
      {feed?.hasMore && !searching ? (
        <View style={styles.more}>
          <Button
            label={feed.loadingMore ? "Loading…" : "Show more plans"}
            variant="secondary"
            loading={feed.loadingMore}
            disabled={feed.status === "loading"}
            onPress={() => api?.loadMoreFeed()}
          />
        </View>
      ) : null}
      <Text style={styles.privacyNote}>Campus venues only · No location tracking</Text>
    </Page>
  );
}

const styles = StyleSheet.create({
  searchBox: { minHeight: 50, flexDirection: "row", alignItems: "center", gap: spacing.md, paddingHorizontal: spacing.lg, borderRadius: radii.md, backgroundColor: colors.surface, borderWidth: 1, borderColor: colors.line },
  searchFocused: { borderColor: colors.primary, boxShadow: `0px 0px 0px 3px ${colors.primaryTint}` },
  searchIcon: { color: colors.primary, fontSize: 23 },
  searchInput: { flex: 1, color: colors.ink, fontSize: typography.label, paddingVertical: spacing.md },
  // The chips wrap, so every choice is visible and nothing scrolls sideways.
  chips: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm },
  count: { color: colors.muted, fontSize: typography.caption },
  resultMeta: { flexDirection: "row", alignItems: "center", gap: spacing.md },
  empty: { alignItems: "center", paddingHorizontal: spacing.xl, paddingVertical: spacing.xxxl, borderRadius: 20, backgroundColor: colors.surface, borderWidth: 1, borderColor: colors.line },
  emptyGlyph: { color: colors.primary, fontSize: 32, marginBottom: spacing.md },
  emptyTitle: { color: colors.ink, fontSize: typography.heading, fontWeight: "700" },
  emptyCopy: { color: colors.muted, fontSize: typography.label, textAlign: "center", marginTop: spacing.sm, lineHeight: 20 },
  loadingCopy: { color: colors.muted, fontSize: typography.label, marginBottom: spacing.md },
  more: { marginTop: spacing.md },
  feedError: { color: colors.danger, fontSize: typography.label, textAlign: "center", marginTop: spacing.md },
  privacyNote: { color: colors.muted, fontSize: typography.caption, textAlign: "center", paddingVertical: spacing.xl },
});
