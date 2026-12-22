import { useState } from "react";
import { useNavigation } from "@react-navigation/native";
import type { NativeStackNavigationProp } from "@react-navigation/native-stack";
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from "react-native";
import { useAuth } from "../auth/AuthContext";
import { Avatar, Button, Card, Chip, Page, PageHeader, SectionTitle, Tag, Field } from "../components/DesignSystem";
import { openTab } from "../navigation/openTab";
import type { RootStackParamList } from "../navigation/types";
import { useModerationApi } from "../moderation/ModerationContext";
import { useProfile } from "../profile/ProfileContext";
import {
  ACTIVITY_CATEGORIES,
  departmentLabel,
  parseInterests,
  profileChanges,
  validateProfileForm,
  type MyProfile,
  type ProfileFormErrors,
} from "../profile/profileService";
import { usePrototypeData } from "../prototype/PrototypeData";
import type { ActivityCategory } from "../prototype/PrototypeData";
import { colors, spacing, typography } from "../theme/tokens";

type Navigation = NativeStackNavigationProp<RootStackParamList>;

export function ProfileScreen() {
  const navigation = useNavigation<Navigation>();
  const { role, setRole } = usePrototypeData();
  const { profile, status, error, reload } = useProfile();
  const { signOut } = useAuth();
  // With the API the administrator role comes from the session (FR-04); the demo keeps its role switch.
  const moderation = useModerationApi();
  const isAdmin = moderation ? moderation.isAdmin : role === "admin";
  return (
    <Page activeTab="Profile" onTabSelect={(tab) => openTab(navigation, tab)}>
      <PageHeader title="Your corner" subtitle="A little about you" />
      {profile ? (
        <ProfileDetails profile={profile} onEdit={() => navigation.navigate("EditProfile")} />
      ) : (
        <ProfileLoadState status={status} message={error?.message} onRetry={reload} />
      )}
      <SectionTitle title="Safety & account" />
      <MenuRow label="Blocked accounts" detail="Manage who can contact you" icon="⊘" onPress={() => navigation.navigate("Safety")} />
      <MenuRow label="Delete account" detail="Remove your account and its data" icon="✕" onPress={() => navigation.navigate("DeleteAccount")} />
      {isAdmin ? (
        <MenuRow label="Review reports" detail="Administrator · moderation" icon="▤" onPress={() => navigation.navigate("AdminReports")} />
      ) : null}
      {moderation ? null : (
        <>
          <SectionTitle title="Prototype role" />
          <View style={styles.chips}>
            <Chip label="Member" selected={role === "member"} onPress={() => setRole("member")} />
            <Chip label="Administrator" selected={role === "admin"} onPress={() => setRole("admin")} />
          </View>
        </>
      )}
      {/* FR-03: the navigator returns to the Welcome screen once the session is gone. */}
      <Pressable accessibilityRole="button" onPress={() => void signOut()} style={styles.signOut}>
        <Text style={styles.signOutText}>Sign out</Text>
      </Pressable>
    </Page>
  );
}

function ProfileDetails({ profile, onEdit }: { profile: MyProfile; onEdit: () => void }) {
  const department = departmentLabel(profile);
  return (
    <>
      <Card style={styles.profileCard}>
        <Avatar initials={getInitials(profile.name)} size={68} />
        <Text style={styles.name}>{profile.name}</Text>
        <Text style={styles.faculty}>{department ? `${department} · İTÜ member` : "İTÜ member"}</Text>
        <Button label="Edit profile" variant="secondary" onPress={onEdit} />
      </Card>
      <SectionTitle title="Things you’re into" />
      <View style={styles.chips}>
        {profile.interests.length > 0
          ? profile.interests.map((interest) => <Tag key={interest} label={interest.toUpperCase()} />)
          : <Text style={styles.preferenceText}>No interests added</Text>}
      </View>
      <SectionTitle title="Your preferences" />
      <Card style={styles.preferenceCard}>
        <Text style={styles.preferenceTitle}>Activities I like</Text>
        <Text style={styles.preferenceText}>
          {profile.activityPreferences.length > 0
            ? profile.activityPreferences.join(" · ")
            : "No activities selected"}
        </Text>
        <View style={styles.divider} />
        <Text style={styles.preferenceTitle}>Campus location</Text>
        <Text style={styles.preferenceText}>Ayazağa · chosen venues only</Text>
      </Card>
    </>
  );
}

/** Shown while the profile loads, or when it couldn't be loaded. */
function ProfileLoadState({ status, message, onRetry }: { status: string; message?: string; onRetry: () => void }) {
  if (status === "error") {
    return (
      <Card style={styles.stateCard}>
        <Text style={styles.preferenceTitle}>We couldn’t load your profile</Text>
        <Text style={styles.preferenceText}>{message}</Text>
        <Button label="Try again" variant="secondary" onPress={onRetry} />
      </Card>
    );
  }
  return (
    <Card style={styles.stateCard}>
      <ActivityIndicator color={colors.primary} />
      <Text style={styles.preferenceText}>Loading your profile…</Text>
    </Card>
  );
}

export function EditProfileScreen() {
  const navigation = useNavigation<Navigation>();
  const { profile, status, error, reload } = useProfile();
  if (!profile) {
    return (
      <Page showTabs={false} avoidKeyboard>
        <PageHeader title="Edit your profile" subtitle="Make your intro feel like you" onBack={() => navigation.goBack()} />
        <ProfileLoadState status={status} message={error?.message} onRetry={reload} />
      </Page>
    );
  }
  return <EditProfileForm profile={profile} onDone={() => navigation.goBack()} />;
}

function EditProfileForm({ profile, onDone }: { profile: MyProfile; onDone: () => void }) {
  const { save } = useProfile();
  const [name, setName] = useState(profile.name);
  const [department, setDepartment] = useState(departmentLabel(profile));
  const [interestText, setInterestText] = useState(profile.interests.join(", "));
  const [activityPreferences, setActivityPreferences] = useState<ActivityCategory[]>(profile.activityPreferences);
  const [errors, setErrors] = useState<ProfileFormErrors>({});
  const [saveError, setSaveError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const saveEdit = async () => {
    const interests = parseInterests(interestText);
    const formErrors = validateProfileForm({ name, department, interests });
    setErrors(formErrors);
    setSaveError(null);
    if (Object.keys(formErrors).length > 0) return;

    const changes = profileChanges(profile, { name, department, interests, activityPreferences });
    if (Object.keys(changes).length === 0) {
      onDone();
      return;
    }
    setSaving(true);
    try {
      await save(changes);
      onDone();
    } catch (reason) {
      const failure = reason as { message: string; field?: "name" };
      if (failure.field === "name") setErrors({ name: failure.message });
      else setSaveError(failure.message);
      setSaving(false);
    }
  };

  return (
    <Page showTabs={false} avoidKeyboard>
      <PageHeader title="Edit your profile" subtitle="Make your intro feel like you" onBack={onDone} />
      <Field label="Name" value={name} onChangeText={setName} placeholder="Your name" error={errors.name} />
      <Field
        label="Faculty or department"
        value={department}
        onChangeText={setDepartment}
        placeholder="Your department"
        error={errors.department}
      />
      <Field
        label="Interests"
        value={interestText}
        onChangeText={setInterestText}
        placeholder="Climbing, chess, coffee"
        multiline
        error={errors.interests}
      />
      <Text style={styles.hint}>Separate interests with commas. Up to 10.</Text>
      <SectionTitle title="Activity preferences" />
      <View style={styles.chips}>
        {ACTIVITY_CATEGORIES.map((option) => (
          <Chip
            key={option}
            label={option}
            selected={activityPreferences.includes(option)}
            onPress={() =>
              setActivityPreferences((current) =>
                current.includes(option)
                  ? current.filter((preference) => preference !== option)
                  : [...current, option],
              )
            }
          />
        ))}
      </View>
      {saveError ? (
        <Text accessibilityRole="alert" style={styles.saveError}>{saveError}</Text>
      ) : null}
      <View style={styles.saveButton}>
        <Button label={saving ? "Saving…" : "Save changes"} onPress={saveEdit} disabled={saving} />
      </View>
    </Page>
  );
}

function getInitials(name: string) {
  return name
    .trim()
    .split(/\s+/)
    .map((part) => part[0])
    .join("")
    .slice(0, 2)
    .toUpperCase();
}

export function MenuRow({
  label,
  detail,
  icon,
  onPress,
  action,
  accessibilityLabel,
}: {
  label: string;
  detail: string;
  icon: string;
  onPress: () => void;
  action?: string;
  accessibilityLabel?: string;
}) {
  return (
    <Pressable accessibilityRole="button" accessibilityLabel={accessibilityLabel} onPress={onPress} style={styles.menuRow}>
      <View style={styles.menuIcon}><Text style={styles.menuGlyph}>{icon}</Text></View>
      <View style={styles.menuText}>
        <Text style={styles.menuTitle}>{label}</Text>
        <Text style={styles.menuDetail}>{detail}</Text>
      </View>
      <Text style={styles.menuAction}>{action ?? "›"}</Text>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  profileCard: { alignItems: "center", paddingVertical: spacing.xl, gap: spacing.sm },
  name: { color: colors.ink, fontSize: typography.heading, fontWeight: "800", marginTop: spacing.sm },
  faculty: { color: colors.muted, fontSize: typography.label, marginBottom: spacing.sm },
  chips: { flexDirection: "row", flexWrap: "wrap", alignItems: "center", gap: spacing.sm },
  preferenceCard: { gap: spacing.sm },
  preferenceTitle: { color: colors.ink, fontSize: typography.label, fontWeight: "700" },
  preferenceText: { color: colors.muted, fontSize: typography.label, lineHeight: 20 },
  divider: { height: 1, backgroundColor: colors.line, marginVertical: spacing.sm },
  menuRow: { flexDirection: "row", alignItems: "center", gap: spacing.md, paddingVertical: spacing.md, borderBottomWidth: 1, borderBottomColor: colors.line },
  menuIcon: { width: 40, height: 40, borderRadius: 14, alignItems: "center", justifyContent: "center", backgroundColor: colors.primarySoft },
  menuGlyph: { color: colors.primary, fontSize: 19 },
  menuText: { flex: 1 },
  menuTitle: { color: colors.ink, fontSize: typography.label, fontWeight: "700" },
  menuDetail: { color: colors.muted, fontSize: typography.caption, marginTop: 3 },
  menuAction: { color: colors.primary, fontSize: typography.label, fontWeight: "700" },
  signOut: { alignItems: "center", paddingVertical: spacing.xl },
  signOutText: { color: colors.danger, fontSize: typography.label, fontWeight: "700" },
  stateCard: { alignItems: "center", gap: spacing.md, paddingVertical: spacing.xl },
  hint: { color: colors.muted, fontSize: typography.caption, marginTop: -spacing.sm },
  saveError: { color: colors.danger, fontSize: typography.label, lineHeight: 20, marginTop: spacing.lg },
  saveButton: { marginTop: spacing.lg },
});
