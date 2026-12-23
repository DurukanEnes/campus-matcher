import { useCallback, useEffect, useState } from "react";
import { useNavigation, useRoute, type RouteProp } from "@react-navigation/native";
import type { NativeStackNavigationProp } from "@react-navigation/native-stack";
import { ActivityIndicator, StyleSheet, Text, View } from "react-native";
import {
  defaultActivityService,
  toActivityApiError,
  usePostOwner,
  type ActivityService,
  type OwnActivityBody,
  type PostChanges,
  type VenueOption,
} from "../activities/activityService";
import {
  dateLabel,
  formatTime,
  NOTE_MAX_LENGTH,
  parseTime,
  periodOf,
  upcomingDates,
  validatePost,
  VENUES,
  type PostErrors,
} from "../activities/postRules";
import { Button, Card, Chip, Field, Page, PageHeader, SectionTitle } from "../components/DesignSystem";
import { ExpandingPanel } from "../components/motion";
import { toCategory } from "../joinActivity/joinActivityService";
import type { ActivityCategory } from "../prototype/PrototypeData";
import { usePrototypeData } from "../prototype/PrototypeData";
import { openTab } from "../navigation/openTab";
import type { RootStackParamList } from "../navigation/types";
import { colors, spacing, typography } from "../theme/tokens";

type Navigation = NativeStackNavigationProp<RootStackParamList>;

/** How many days the date choice shows at first (Hick's law). */
const FIRST_DATES = 3;
type CreateRoute = RouteProp<RootStackParamList, "CreateActivity">;
const activityCategories: ActivityCategory[] = ["Library", "Gym", "Cafeteria"];

function displayTime(value: string): string {
  const minutes = parseTime(value);
  return minutes === undefined ? value.trim() : formatTime(minutes);
}

/** "19:00" from "19:00:00"; the API sends seconds. */
function apiTime(value: string): string {
  return value.slice(0, 5);
}

type VenueState = { lists: Partial<Record<ActivityCategory, VenueOption[]>>; error: string | null };

type CreateActivityScreenProps = {
  now?: () => Date;
  /** For tests; the app uses the shared API client. */
  activityService?: ActivityService;
};

/**
 * Add Activity (FR-06, FR-07). With the API, the same form edits or deletes one
 * of the member's own posts (FR-08) when it is opened with an activityId.
 */
export default function CreateActivityScreen({
  now = () => new Date(),
  activityService = defaultActivityService,
}: CreateActivityScreenProps) {
  const navigation = useNavigation<Navigation>();
  const route = useRoute<CreateRoute>();
  const { addActivity } = usePrototypeData();
  const owner = usePostOwner();
  const activityId = owner ? route.params?.activityId : undefined;
  const editing = activityId !== undefined;

  const [today] = useState(now);
  const [dates] = useState(() => upcomingDates(today));
  const [category, setCategory] = useState<ActivityCategory>("Library");
  const [venue, setVenue] = useState<string | null>(null);
  const [date, setDate] = useState(dates[0].iso);
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const [note, setNote] = useState("");
  const [errors, setErrors] = useState<PostErrors>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [confirmingDelete, setConfirmingDelete] = useState(false);
  const [showAllDates, setShowAllDates] = useState(false);

  // ---- Venues (WBS-4.1): loaded per category with the API, fixed in demo mode.
  const [venues, setVenues] = useState<VenueState>({ lists: {}, error: null });
  const apiVenues = venues.lists[category];
  const venueNames = owner ? apiVenues?.map((item) => item.name) ?? [] : VENUES[category];

  const loadVenues = useCallback(
    (forCategory: ActivityCategory) => {
      setVenues((current) => ({ ...current, error: null }));
      activityService
        .getVenues(forCategory)
        .then((list) => setVenues((current) => ({ lists: { ...current.lists, [forCategory]: list }, error: null })))
        .catch((error: unknown) => setVenues((current) => ({ ...current, error: toActivityApiError(error).message })));
    },
    [activityService],
  );

  const venuesMissing = Boolean(owner) && apiVenues === undefined;
  useEffect(() => {
    if (venuesMissing) loadVenues(category);
  }, [category, loadVenues, venuesMissing]);

  // ---- The post being edited.
  const [original, setOriginal] = useState<OwnActivityBody | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);

  useEffect(() => {
    if (activityId === undefined) return;
    let active = true;
    activityService
      .get(Number(activityId))
      .then((post) => {
        if (!active) return;
        setOriginal(post);
        setCategory(toCategory(post.category));
        setVenue(post.venue.name);
        setDate(post.planned_date);
        setStart(apiTime(post.start_time));
        setEnd(apiTime(post.end_time));
        setNote(post.note ?? "");
      })
      .catch((error: unknown) => {
        if (active) setLoadError(toActivityApiError(error).message);
      });
    return () => {
      active = false;
    };
  }, [activityId, activityService]);

  const chooseCategory = (item: ActivityCategory) => {
    setCategory(item);
    setVenue(null);
  };

  // A post planned beyond the next seven days keeps its own date chip when edited.
  const allDates = dates.some((item) => item.iso === date) ? dates : [...dates, { iso: date, label: dateLabel(date, today) }];
  // The first days are enough for most plans; the rest come on request.
  const dateChips = showAllDates ? allDates : allDates.filter((item, index) => index < FIRST_DATES || item.iso === date);

  const sameTime = (typed: string, saved: string) => {
    const minutes = parseTime(typed);
    return minutes !== undefined && formatTime(minutes) === apiTime(saved);
  };
  const windowChanged =
    !original || date !== original.planned_date || !sameTime(start, original.start_time) || !sameTime(end, original.end_time);

  const finish = () => openTab(navigation, "Home");

  const send = async (request: () => Promise<unknown>) => {
    setSaving(true);
    setFormError(null);
    try {
      await request();
      finish();
    } catch (reason) {
      const error = toActivityApiError(reason);
      if (error.field) setErrors({ [error.field]: error.message });
      else setFormError(error.message);
    } finally {
      setSaving(false);
    }
  };

  const publish = () => {
    const draft = { category, venue, date, start, end };
    const found = validatePost(draft, now(), venueNames);
    // The server checks the time window of an edited post only when it changes,
    // so the note of an activity that has already started can still be edited.
    if (!windowChanged) {
      delete found.start;
      delete found.end;
    }
    setErrors(found);
    setFormError(null);
    if (Object.keys(found).length > 0 || !venue) return;

    const startMinutes = parseTime(start)!;
    const endMinutes = parseTime(end)!;
    if (!owner) {
      addActivity({
        category,
        venue,
        date: dateLabel(date, now()),
        time: `${formatTime(startMinutes)}–${displayTime(end)}`,
        period: periodOf(startMinutes),
        note: note.trim(),
      });
      finish();
      return;
    }

    const venueId = apiVenues?.find((item) => item.name === venue)?.id;
    if (venueId === undefined) return;
    const window = { date, start: formatTime(startMinutes), end: formatTime(endMinutes) };

    if (!original) {
      void send(() => activityService.create({ category, venueId, ...window, note }));
      return;
    }

    const changes: PostChanges = {};
    const categoryChanged = category !== toCategory(original.category);
    if (categoryChanged) changes.category = category;
    if (categoryChanged || venueId !== original.venue.id) changes.venueId = venueId;
    if (windowChanged) Object.assign(changes, window);
    if (note.trim() !== (original.note ?? "")) changes.note = note;
    if (Object.keys(changes).length === 0) {
      finish();
      return;
    }
    void send(() => activityService.update(original.id, changes));
  };

  const deletePost = () => {
    if (!original) return;
    setConfirmingDelete(false);
    void send(() => activityService.remove(original.id));
  };

  const title = editing ? "Change your plan" : "Make a little plan";
  const subtitle = editing ? "Edit the details or remove the post" : "A place, a time, and an open invite";

  if (editing && !original) {
    return (
      <Page showTabs={false}>
        <PageHeader title={title} subtitle={subtitle} onBack={() => navigation.goBack()} />
        {loadError ? (
          <Card style={styles.stateCard}>
            <Text accessibilityRole="alert" style={styles.stateBody}>{loadError}</Text>
            <Button label="Back to Home" variant="secondary" onPress={finish} />
          </Card>
        ) : (
          <View style={styles.loading}>
            <ActivityIndicator color={colors.primary} />
            <Text style={styles.helper}>Loading your plan…</Text>
          </View>
        )}
      </Page>
    );
  }

  if (original && original.status !== "OPEN") {
    return (
      <Page showTabs={false}>
        <PageHeader title={title} subtitle={subtitle} onBack={() => navigation.goBack()} />
        <Card style={styles.stateCard}>
          <Text style={styles.stateTitle}>This plan is matched</Text>
          <Text style={styles.stateBody}>
            {original.category} · {original.venue.name}, {dateLabel(original.planned_date, today)}{" "}
            {apiTime(original.start_time)}–{apiTime(original.end_time)}. A matched plan can’t be changed; agree on
            the details in its chat.
          </Text>
          <Button
            label="See requests for your plans"
            variant="secondary"
            onPress={() => navigation.navigate("Requests", { tab: "Incoming" })}
          />
        </Card>
        {/* FR-28: a matched plan can still be deleted; the server cancels the match first. */}
        <View style={styles.editActions}>
          {formError ? (
            <Text accessibilityRole="alert" style={styles.formError}>
              {formError}
            </Text>
          ) : null}
          <ExpandingPanel
            open={confirmingDelete}
            closed={<Button label="Delete this plan" variant="quiet" onPress={() => setConfirmingDelete(true)} disabled={saving} />}
          >
            <Text style={styles.stateTitle}>Delete this matched plan?</Text>
            <Text style={styles.stateBody}>
              The match is cancelled and your companion is told. The plan, its requests, and its chats are deleted.
            </Text>
            <Button label={saving ? "Deleting…" : "Yes, delete it"} variant="danger" onPress={deletePost} loading={saving} />
            <Button label="Keep it" variant="secondary" onPress={() => setConfirmingDelete(false)} />
          </ExpandingPanel>
        </View>
      </Page>
    );
  }

  const timePreview = start || end ? `${displayTime(start) || "--:--"}–${displayTime(end) || "--:--"}` : "Add a time";

  return (
    <Page showTabs={false} avoidKeyboard>
      <PageHeader title={title} subtitle={subtitle} onBack={() => navigation.goBack()} />
      <Text style={styles.step}>01  /  YOUR ACTIVITY</Text>
      <View style={styles.chips}>
        {activityCategories.map((item) => (
          <Chip key={item} label={item} selected={category === item} onPress={() => chooseCategory(item)} />
        ))}
      </View>

      <SectionTitle title="Where should people meet?" />
      <Text style={styles.helper}>Choose a spot from the İTÜ campus venue list.</Text>
      {owner && venues.error && !apiVenues ? (
        <View style={styles.venueState}>
          <Text accessibilityRole="alert" style={styles.errorText}>{venues.error}</Text>
          <Button label="Try again" variant="secondary" onPress={() => loadVenues(category)} />
        </View>
      ) : owner && !apiVenues ? (
        <View style={styles.venueState}>
          <ActivityIndicator color={colors.primary} />
        </View>
      ) : (
        <View style={styles.venueChips}>
          {venueNames.map((item) => (
            <Chip key={item} label={item} selected={venue === item} onPress={() => setVenue(item)} />
          ))}
        </View>
      )}
      {errors.venue ? (
        <Text accessibilityRole="alert" style={styles.error}>
          {errors.venue}
        </Text>
      ) : null}

      <SectionTitle title="When?" />
      <View style={styles.chips}>
        {dateChips.map((item) => (
          <Chip key={item.iso} label={item.label} selected={date === item.iso} onPress={() => setDate(item.iso)} />
        ))}
        {dateChips.length < allDates.length ? <Chip label="More days" onPress={() => setShowAllDates(true)} /> : null}
      </View>
      <View style={styles.timeRow}>
        <View style={styles.timeField}>
          <Field label="Start time" value={start} onChangeText={setStart} placeholder="19:00" error={errors.start} />
        </View>
        <View style={styles.timeField}>
          <Field label="End time" value={end} onChangeText={setEnd} placeholder="23:00" error={errors.end} />
        </View>
      </View>
      <Text style={styles.helper}>Use the 24-hour format. An activity ends by 23:59 of its day.</Text>
      <Field label="A note for your campus buddy" value={note} onChangeText={setNote} placeholder="What are you planning to do? (optional)" multiline maxLength={NOTE_MAX_LENGTH} />

      <Card style={styles.preview}>
        <View style={styles.previewTop}>
          <Text style={styles.previewLabel}>YOUR INVITE PREVIEW</Text>
          <Text style={styles.sparkle}>✳</Text>
        </View>
        <Text style={styles.previewTitle}>{category} · {venue ?? "Choose a venue"}</Text>
        <Text style={styles.previewTime}>{dateLabel(date, today)} · {timePreview}</Text>
        {note ? <Text style={styles.previewNote}>{note}</Text> : null}
      </Card>
      <View style={styles.gpsNote}><Text style={styles.gpsIcon}>◎</Text><Text style={styles.gpsText}>Campus venues only. We never use your GPS location.</Text></View>
      {formError ? (
        <Text accessibilityRole="alert" style={styles.formError}>
          {formError}
        </Text>
      ) : null}
      <Button
        label={editing ? (saving ? "Saving…" : "Save changes") : saving ? "Publishing…" : "Publish activity"}
        icon={editing ? undefined : "↗"}
        onPress={publish}
        loading={saving}
      />

      {editing ? (
        <View style={styles.editActions}>
          <Button
            label="See requests for your plans"
            variant="quiet"
            onPress={() => navigation.navigate("Requests", { tab: "Incoming" })}
          />
          <ExpandingPanel
            open={confirmingDelete}
            closed={<Button label="Delete this plan" variant="quiet" onPress={() => setConfirmingDelete(true)} disabled={saving} />}
          >
            <Text style={styles.stateTitle}>Delete this plan?</Text>
            <Text style={styles.stateBody}>Its pending join requests and their chats are deleted too.</Text>
            <Button label="Yes, delete it" variant="danger" onPress={deletePost} loading={saving} />
            <Button label="Keep it" variant="secondary" onPress={() => setConfirmingDelete(false)} />
          </ExpandingPanel>
        </View>
      ) : (
        <Text style={styles.footer}>You can edit or remove your post from Home.</Text>
      )}
    </Page>
  );
}

const styles = StyleSheet.create({
  step: { color: colors.primary, fontSize: typography.caption, fontWeight: "800", letterSpacing: 1.4, marginBottom: spacing.md },
  chips: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm, marginBottom: spacing.lg },
  helper: { color: colors.muted, fontSize: typography.label, marginTop: -spacing.sm, marginBottom: spacing.md, lineHeight: 20 },
  venueChips: { gap: spacing.sm, marginBottom: spacing.lg },
  venueState: { gap: spacing.sm, alignItems: "flex-start", marginBottom: spacing.lg },
  error: { color: colors.danger, fontSize: typography.caption, marginTop: -spacing.sm, marginBottom: spacing.lg },
  errorText: { color: colors.danger, fontSize: typography.label, lineHeight: 20 },
  formError: { color: colors.danger, fontSize: typography.label, lineHeight: 20, marginBottom: spacing.md },
  timeRow: { flexDirection: "row", gap: spacing.md },
  timeField: { flex: 1 },
  preview: { backgroundColor: colors.primarySoft, borderColor: colors.primarySoft, shadowColor: colors.primary, marginBottom: spacing.lg },
  previewTop: { flexDirection: "row", justifyContent: "space-between", alignItems: "center" },
  previewLabel: { color: colors.primary, fontSize: typography.caption, fontWeight: "800", letterSpacing: 1.2 },
  sparkle: { color: colors.primary, fontSize: 21 },
  previewTitle: { color: colors.ink, fontSize: typography.body, fontWeight: "700", marginTop: spacing.md },
  previewTime: { color: colors.muted, fontSize: typography.label, marginTop: spacing.xs },
  previewNote: { color: colors.ink, fontSize: typography.label, marginTop: spacing.md, lineHeight: 20 },
  gpsNote: { flexDirection: "row", alignItems: "center", gap: spacing.sm, marginBottom: spacing.lg },
  gpsIcon: { color: colors.primary, fontSize: 18 },
  gpsText: { flex: 1, color: colors.muted, fontSize: typography.caption },
  footer: { color: colors.muted, textAlign: "center", fontSize: typography.caption, paddingVertical: spacing.lg },
  editActions: { gap: spacing.sm, marginTop: spacing.md, paddingBottom: spacing.lg },
  stateCard: { gap: spacing.sm, marginTop: spacing.lg },
  stateTitle: { color: colors.ink, fontSize: typography.body, fontWeight: "700" },
  stateBody: { color: colors.muted, fontSize: typography.label, lineHeight: 20, marginBottom: spacing.sm },
  loading: { alignItems: "center", gap: spacing.md, paddingVertical: spacing.xxxl },
});
