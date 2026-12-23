import { useEffect, useState, type PropsWithChildren, type ReactNode } from "react";
import {
  ActivityIndicator,
  Keyboard,
  KeyboardAvoidingView,
  Platform,
  Pressable,
  ScrollView,
  type StyleProp,
  StyleSheet,
  Text,
  TextInput,
  type TextStyle,
  View,
  type ViewStyle,
} from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";
import { easedGradient } from "../theme/gradients";
import { colors, radii, spacing, touchTarget, typography } from "../theme/tokens";
import { CrossfadeIcon, Pulse } from "./motion";

export type TabName = "Home" | "ActivityFeed" | "Requests" | "Profile";

const tabItems: { name: TabName; label: string; icon: string }[] = [
  { name: "Home", label: "Home", icon: "⌂" },
  { name: "ActivityFeed", label: "Explore", icon: "⌕" },
  { name: "Requests", label: "Requests", icon: "♡" },
  { name: "Profile", label: "Profile", icon: "○" },
];

function useKeyboardOpen(): boolean {
  const [open, setOpen] = useState(false);
  useEffect(() => {
    const ios = Platform.OS === "ios";
    const shown = Keyboard.addListener(ios ? "keyboardWillShow" : "keyboardDidShow", () => setOpen(true));
    const hidden = Keyboard.addListener(ios ? "keyboardWillHide" : "keyboardDidHide", () => setOpen(false));
    return () => {
      shown.remove();
      hidden.remove();
    };
  }, []);
  return open;
}

/** Keeps the last content above the home indicator; not needed while the keyboard covers it. */
function BottomInset() {
  return useKeyboardOpen() ? null : <SafeAreaView edges={["bottom"]} />;
}

export function Page({
  children,
  activeTab,
  showTabs = true,
  onTabSelect,
  scrollable = true,
  avoidKeyboard = false,
}: PropsWithChildren<{
  activeTab?: TabName;
  showTabs?: boolean;
  onTabSelect?: (tab: TabName) => void;
  scrollable?: boolean;
  /** Lifts the page above the keyboard, for screens with an input at the bottom. */
  avoidKeyboard?: boolean;
}>) {
  const hasTabs = Boolean(showTabs && onTabSelect);
  const page = (
    <SafeAreaView style={styles.safeArea} edges={["top", "left", "right"]} testID="page-safe-area">
      {scrollable ? (
        <ScrollView
          style={styles.scroll}
          contentContainerStyle={styles.pageContent}
          // The page follows the finger past its edge and springs back, also when it is short.
          alwaysBounceVertical
          overScrollMode="always"
          keyboardShouldPersistTaps="handled"
          showsVerticalScrollIndicator={false}
        >
          {children}
          {hasTabs ? null : <BottomInset />}
        </ScrollView>
      ) : (
        <View style={[styles.scroll, styles.pageContent]}>
          {children}
          {hasTabs ? null : <BottomInset />}
        </View>
      )}
      {showTabs && onTabSelect ? (
        <BottomTabs activeTab={activeTab} onTabSelect={onTabSelect} />
      ) : null}
    </SafeAreaView>
  );

  if (!avoidKeyboard) return page;
  // KeyboardAvoidingView compares its layout (relative to its parent) with the keyboard
  // position on the screen, so it must start at the top of the screen, outside the safe
  // area. Android apps are edge-to-edge, so "padding" is used on both platforms.
  return (
    <KeyboardAvoidingView behavior="padding" style={styles.keyboardAvoider} testID="page-keyboard-avoider">
      {page}
    </KeyboardAvoidingView>
  );
}

export function BrandMark({ size = 42 }: { size?: number }) {
  return (
    <View
      accessibilityLabel="CampusMatcher"
      needsOffscreenAlphaCompositing
      style={[styles.brandMark, { width: size, height: size, borderRadius: size * 0.34 }]}
    >
      <View style={styles.brandLeaf} />
      <View style={styles.brandDot} />
    </View>
  );
}

export function PageHeader({
  title,
  subtitle,
  onBack,
  action,
  inline = false,
}: {
  title: string;
  subtitle?: string;
  onBack?: () => void;
  action?: ReactNode;
  /** Keeps the back button beside the title where height is scarce (chat). */
  inline?: boolean;
}) {
  // Above the title, so that the title starts on the same line as the rest of the page.
  const back = onBack ? (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel="Go back"
      hitSlop={spacing.sm}
      onPress={onBack}
      style={({ pressed }) => [styles.backButton, pressed ? styles.backPressed : null]}
    >
      <Text style={styles.backGlyph}>‹</Text>
    </Pressable>
  ) : null;
  return (
    <View style={styles.header}>
      {inline ? null : back}
      <View style={styles.headerTitleRow}>
        {inline ? back : null}
        <View style={styles.headerText}>
          <Text style={styles.headerTitle}>{title}</Text>
          {subtitle ? <Text style={styles.headerSubtitle}>{subtitle}</Text> : null}
        </View>
        {action}
      </View>
    </View>
  );
}

export function SectionTitle({
  title,
  action,
}: {
  title: string;
  action?: ReactNode;
}) {
  return (
    <View style={styles.sectionTitleRow}>
      <Text style={styles.sectionTitle}>{title}</Text>
      {action}
    </View>
  );
}

export function Card({
  children,
  style,
}: PropsWithChildren<{ style?: StyleProp<ViewStyle> }>) {
  return <View style={[styles.card, style]}>{children}</View>;
}

export function Button({
  label,
  onPress,
  variant = "primary",
  icon,
  disabled = false,
  loading = false,
}: {
  label: string;
  onPress: () => void;
  variant?: "primary" | "secondary" | "quiet" | "danger";
  icon?: string;
  disabled?: boolean;
  /** The action is running: shows a spinner beside the label and blocks a second press. */
  loading?: boolean;
}) {
  const blocked = disabled || loading;
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={label}
      accessibilityState={{ disabled: blocked, busy: loading }}
      disabled={blocked}
      // The label and the background fade as one, without showing through each other.
      needsOffscreenAlphaCompositing
      onPress={onPress}
      style={({ pressed }) => [
        styles.button,
        buttonStyles[variant],
        pressed && !blocked ? styles.buttonPressed : null,
        disabled && !loading ? styles.buttonDisabled : null,
      ]}
    >
      {loading ? (
        <ActivityIndicator size="small" color={textButtonStyles[variant].color} />
      ) : icon ? (
        <Text style={[styles.buttonIcon, textButtonStyles[variant]]}>{icon}</Text>
      ) : null}
      <Text
        adjustsFontSizeToFit
        minimumFontScale={0.8}
        numberOfLines={1}
        style={[styles.buttonText, textButtonStyles[variant]]}
      >
        {label}
      </Text>
    </Pressable>
  );
}

/** A quiet text button. Its label lines up with the page; the pressed highlight sticks out around it. */
export function TextAction({
  label,
  onPress,
  role = "button",
  tone = "primary",
}: {
  label: string;
  onPress: () => void;
  role?: "button" | "link";
  tone?: "primary" | "danger";
}) {
  return (
    <Pressable
      accessibilityRole={role}
      onPress={onPress}
      style={({ pressed }) => [styles.textAction, pressed ? styles.textActionPressed : null]}
    >
      <Text style={[styles.textActionLabel, tone === "danger" ? styles.textActionDanger : null]}>{label}</Text>
    </Pressable>
  );
}

export function Chip({
  label,
  selected = false,
  onPress,
}: {
  label: string;
  selected?: boolean;
  onPress: () => void;
}) {
  return (
    <Pulse trigger={selected ? "selected" : null}>
      <Pressable
        accessibilityRole="button"
        accessibilityState={{ selected }}
        onPress={onPress}
        style={[styles.chip, selected ? styles.chipSelected : null]}
      >
        <Text style={[styles.chipText, selected ? styles.chipTextSelected : null]}>{label}</Text>
      </Pressable>
    </Pulse>
  );
}

export function Tag({
  label,
  tone = "green",
}: {
  label: string;
  tone?: "green" | "peach" | "lavender" | "muted";
}) {
  return (
    // A status that changes while it is on screen (PENDING to MATCHED) pulses once.
    <Pulse trigger={label} style={[styles.tag, tagStyles[tone]]}>
      <Text numberOfLines={1} style={[styles.tagText, tagTextStyles[tone]]}>
        {label}
      </Text>
    </Pulse>
  );
}

/** Someone's words, with the opening quotation mark in the margin so that the lines start together. */
export function HangingQuote({ children, style }: { children: string; style?: StyleProp<TextStyle> }) {
  return (
    <View>
      <Text accessibilityElementsHidden importantForAccessibility="no" style={[style, styles.quoteMark]}>
        “
      </Text>
      <Text style={style}>{`${children}”`}</Text>
    </View>
  );
}

function EyeIcon({ crossed }: { crossed: boolean }) {
  return (
    <View style={styles.eye}>
      <View style={styles.eyeLidBox}>
        <View style={styles.eyeLid} />
      </View>
      <View style={styles.eyePupil} />
      {crossed ? (
        <>
          <View style={[styles.eyeSlash, styles.eyeSlashGap]} />
          <View style={styles.eyeSlash} />
        </>
      ) : null}
    </View>
  );
}

export function Avatar({
  initials,
  size = 44,
  tone = "green",
}: {
  initials: string;
  size?: number;
  tone?: "green" | "peach" | "lavender";
}) {
  return (
    <View
      style={[
        styles.avatar,
        avatarStyles[tone],
        { width: size, height: size, borderRadius: size / 2 },
      ]}
    >
      <Text style={styles.avatarText}>{initials}</Text>
    </View>
  );
}

export function Field({
  label,
  value,
  onChangeText,
  placeholder,
  multiline = false,
  keyboardType,
  secureTextEntry = false,
  error,
  maxLength,
  code = false,
}: {
  label: string;
  value: string;
  onChangeText: (value: string) => void;
  placeholder: string;
  multiline?: boolean;
  keyboardType?: "default" | "email-address" | "number-pad";
  secureTextEntry?: boolean;
  error?: string;
  maxLength?: number;
  /** A one-time code: wide digits of equal width, with a slashed zero where the platform has one. */
  code?: boolean;
}) {
  const [focused, setFocused] = useState(false);
  const [shown, setShown] = useState(false);
  const plain = secureTextEntry || code || keyboardType === "email-address";
  return (
    <View style={styles.fieldGroup}>
      <Text style={styles.fieldLabel}>{label}</Text>
      <View
        testID="field-box"
        style={[
          styles.fieldBox,
          multiline ? styles.multilineBox : null,
          focused ? styles.fieldFocused : null,
          error ? styles.fieldInvalid : null,
          error && focused ? styles.fieldInvalidFocused : null,
        ]}
      >
        <TextInput
          accessibilityLabel={label}
          autoCapitalize={plain ? "none" : "sentences"}
          autoCorrect={plain ? false : undefined}
          autoComplete={secureTextEntry ? "password" : code ? "one-time-code" : keyboardType === "email-address" ? "email" : undefined}
          keyboardType={keyboardType ?? "default"}
          multiline={multiline}
          maxLength={maxLength}
          onBlur={() => setFocused(false)}
          onChangeText={onChangeText}
          onFocus={() => setFocused(true)}
          placeholder={placeholder}
          placeholderTextColor={colors.muted}
          secureTextEntry={secureTextEntry && !shown}
          style={[styles.field, multiline ? styles.multilineField : null, code ? styles.codeField : null]}
          value={value}
        />
        {secureTextEntry ? (
          <Pressable
            accessibilityRole="button"
            accessibilityLabel={shown ? "Hide password" : "Show password"}
            onPress={() => setShown((current) => !current)}
            style={styles.eyeButton}
          >
            <CrossfadeIcon active={shown} size={24} on={<EyeIcon crossed />} off={<EyeIcon crossed={false} />} />
          </Pressable>
        ) : null}
      </View>
      {error ? (
        <Text accessibilityRole="alert" style={styles.fieldError}>
          {error}
        </Text>
      ) : null}
    </View>
  );
}

function BottomTabs({
  activeTab,
  onTabSelect,
}: {
  activeTab?: TabName;
  onTabSelect: (tab: TabName) => void;
}) {
  return (
    <SafeAreaView edges={["bottom"]} style={styles.tabArea}>
      {/* The page fades out above the bar instead of being cut. */}
      <View pointerEvents="none" style={styles.tabFade} />
      <View accessibilityRole="tablist" style={styles.tabBar}>
        {tabItems.map((item) => (
          <Pressable
            key={item.name}
            accessibilityRole="tab"
            accessibilityState={{ selected: activeTab === item.name }}
            onPress={() => onTabSelect(item.name)}
            style={styles.tabItem}
          >
            <Text style={[styles.tabIcon, activeTab === item.name ? styles.tabActive : null]}>
              {item.icon}
            </Text>
            <Text style={[styles.tabLabel, activeTab === item.name ? styles.tabActive : null]}>
              {item.label}
            </Text>
          </Pressable>
        ))}
      </View>
    </SafeAreaView>
  );
}

const buttonStyles = StyleSheet.create({
  primary: {
    backgroundColor: colors.primary,
    // On a colour, a shadow takes that colour; a grey one looks dirty.
    shadowColor: colors.primary,
    shadowOpacity: 0.22,
    shadowRadius: 10,
    shadowOffset: { width: 0, height: 4 },
  },
  secondary: { backgroundColor: colors.primarySoft },
  quiet: { backgroundColor: "transparent" },
  danger: { backgroundColor: colors.dangerSoft },
});

const textButtonStyles = StyleSheet.create({
  primary: { color: colors.surface },
  secondary: { color: colors.primaryDark },
  quiet: { color: colors.primary },
  danger: { color: colors.danger },
});

const tagStyles = StyleSheet.create({
  green: { backgroundColor: colors.primarySoft },
  peach: { backgroundColor: colors.peach },
  lavender: { backgroundColor: colors.lavender },
  muted: { backgroundColor: colors.canvas },
});

const tagTextStyles = StyleSheet.create({
  green: { color: colors.primaryDark },
  peach: { color: colors.ink },
  lavender: { color: colors.ink },
  muted: { color: colors.muted },
});

const avatarStyles = StyleSheet.create({
  green: { backgroundColor: colors.primarySoft },
  peach: { backgroundColor: colors.peach },
  lavender: { backgroundColor: colors.lavender },
});

const styles = StyleSheet.create({
  safeArea: { flex: 1, backgroundColor: colors.canvas },
  keyboardAvoider: { flex: 1, backgroundColor: colors.canvas },
  scroll: { flex: 1 },
  pageContent: { paddingHorizontal: spacing.xl, paddingBottom: spacing.xl },
  brandMark: {
    alignItems: "center",
    justifyContent: "center",
    backgroundColor: colors.primary,
    overflow: "hidden",
  },
  brandLeaf: {
    width: "45%",
    height: "58%",
    borderRadius: radii.pill,
    backgroundColor: colors.lime,
    transform: [{ rotate: "-35deg" }],
  },
  brandDot: {
    position: "absolute",
    width: 7,
    height: 7,
    right: "19%",
    top: "19%",
    borderRadius: radii.pill,
    backgroundColor: colors.surface,
  },
  header: { gap: spacing.md, paddingTop: spacing.sm, paddingBottom: spacing.xl },
  headerTitleRow: { flexDirection: "row", alignItems: "center", gap: spacing.md },
  backButton: {
    width: touchTarget,
    height: touchTarget,
    borderRadius: radii.pill,
    alignItems: "center",
    justifyContent: "center",
    backgroundColor: colors.surface,
    borderWidth: 1,
    borderColor: colors.line,
  },
  backPressed: { backgroundColor: colors.primarySoft },
  backGlyph: { color: colors.ink, fontSize: 30, lineHeight: 34, marginTop: -4 },
  headerText: { flex: 1 },
  headerTitle: { color: colors.ink, fontSize: typography.title, fontWeight: "800", letterSpacing: -0.5 },
  headerSubtitle: { color: colors.muted, fontSize: typography.label, marginTop: 3 },
  sectionTitleRow: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
    marginTop: spacing.xl,
    marginBottom: spacing.md,
  },
  sectionTitle: { color: colors.ink, fontSize: typography.heading, fontWeight: "700" },
  card: {
    backgroundColor: colors.surface,
    borderColor: colors.line,
    borderWidth: 1,
    borderRadius: radii.lg,
    padding: spacing.lg,
    shadowColor: colors.shadow,
    shadowOpacity: 0.04,
    shadowRadius: 16,
    shadowOffset: { width: 0, height: 6 },
    elevation: 1,
  },
  button: {
    minHeight: 50,
    borderRadius: radii.md,
    paddingHorizontal: spacing.lg,
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    gap: spacing.sm,
  },
  buttonPressed: { opacity: 0.82, transform: [{ scale: 0.99 }] },
  buttonDisabled: { opacity: 0.5 },
  buttonText: { fontSize: typography.body, fontWeight: "700" },
  buttonIcon: { fontSize: 19, fontWeight: "600" },
  textAction: {
    minHeight: touchTarget,
    justifyContent: "center",
    marginHorizontal: -spacing.md,
    paddingHorizontal: spacing.md,
    borderRadius: radii.sm,
  },
  textActionPressed: { backgroundColor: colors.primarySoft },
  textActionLabel: { color: colors.primary, fontSize: typography.label, fontWeight: "700" },
  textActionDanger: { color: colors.danger },
  chip: {
    minHeight: touchTarget,
    justifyContent: "center",
    borderRadius: radii.pill,
    borderWidth: 1,
    borderColor: colors.line,
    backgroundColor: colors.surface,
    paddingHorizontal: spacing.lg,
    paddingVertical: spacing.sm,
  },
  chipSelected: { backgroundColor: colors.primary, borderColor: colors.primary },
  chipText: { color: colors.muted, fontSize: typography.label, fontWeight: "600" },
  chipTextSelected: { color: colors.surface },
  tag: { alignSelf: "flex-start", borderRadius: radii.pill, paddingHorizontal: 10, paddingVertical: 6 },
  tagText: { fontSize: typography.caption, fontWeight: "700" },
  quoteMark: { position: "absolute", left: -7 },
  avatar: { alignItems: "center", justifyContent: "center" },
  avatarText: { color: colors.ink, fontSize: typography.label, fontWeight: "800" },
  fieldGroup: { marginBottom: spacing.lg },
  fieldFocused: { borderColor: colors.primary, boxShadow: `0px 0px 0px 3px ${colors.primaryTint}` },
  fieldInvalid: { borderColor: colors.danger },
  fieldInvalidFocused: { boxShadow: `0px 0px 0px 3px ${colors.dangerSoft}` },
  fieldError: { color: colors.danger, fontSize: typography.caption, marginTop: spacing.sm },
  fieldLabel: { color: colors.ink, fontSize: typography.label, fontWeight: "700", marginBottom: spacing.sm },
  fieldBox: {
    minHeight: 50,
    flexDirection: "row",
    alignItems: "center",
    borderWidth: 1,
    borderColor: colors.line,
    borderRadius: radii.md,
    backgroundColor: colors.surface,
  },
  multilineBox: { alignItems: "stretch" },
  field: {
    flex: 1,
    alignSelf: "stretch",
    paddingHorizontal: spacing.lg,
    color: colors.ink,
    fontSize: typography.body,
  },
  codeField: {
    fontFamily: Platform.select({ ios: "Menlo", default: "monospace" }),
    fontSize: typography.heading,
    letterSpacing: 6,
  },
  eyeButton: { width: 50, height: 48, alignItems: "center", justifyContent: "center" },
  eye: { width: 24, height: 24, alignItems: "center", justifyContent: "center" },
  // A square with two round corners, turned by 45 degrees and flattened, is an eyelid.
  eyeLidBox: { position: "absolute", transform: [{ scaleY: 0.72 }] },
  eyeLid: {
    width: 16,
    height: 16,
    borderWidth: 1.75,
    borderColor: colors.primary,
    borderTopLeftRadius: 13,
    borderBottomRightRadius: 13,
    transform: [{ rotate: "45deg" }],
  },
  eyePupil: { width: 6, height: 6, borderRadius: 3, backgroundColor: colors.primary },
  eyeSlash: {
    position: "absolute",
    width: 24,
    height: 2,
    borderRadius: 1,
    backgroundColor: colors.primary,
    transform: [{ rotate: "45deg" }],
  },
  // Separates the line from the eye behind it.
  eyeSlashGap: { height: 5, backgroundColor: colors.surface },
  multilineField: { minHeight: 96, paddingTop: spacing.md, textAlignVertical: "top" },
  tabArea: { backgroundColor: colors.surface },
  tabFade: {
    position: "absolute",
    top: -spacing.xl,
    left: 0,
    right: 0,
    height: spacing.xl,
    backgroundImage: easedGradient(colors.canvas, colors.canvas, 180, [0, 1]),
  },
  tabBar: {
    flexDirection: "row",
    paddingTop: spacing.sm,
    paddingBottom: spacing.xs,
    borderTopWidth: 1,
    borderColor: colors.line,
    backgroundColor: colors.surface,
  },
  tabItem: { flex: 1, minHeight: 48, alignItems: "center", justifyContent: "center", gap: 2 },
  tabIcon: { fontSize: 20, color: colors.muted },
  tabLabel: { color: colors.muted, fontSize: typography.caption, fontWeight: "600" },
  tabActive: { color: colors.primary, fontWeight: "800" },
});
