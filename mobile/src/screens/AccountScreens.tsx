import { useState } from "react";
import { useNavigation } from "@react-navigation/native";
import type { NativeStackNavigationProp } from "@react-navigation/native-stack";
import { StyleSheet, Text, View } from "react-native";
import { useAuth } from "../auth/AuthContext";
import { AuthError } from "../auth/types";
import { Button, Field, Page, PageHeader } from "../components/DesignSystem";
import type { RootStackParamList } from "../navigation/types";
import { colors, radii, spacing, typography } from "../theme/tokens";
import { authErrorMessage } from "./AuthScreens";

type Navigation = NativeStackNavigationProp<RootStackParamList>;

/**
 * FR-25 (WBS-2.5): the member deletes their account after confirming with their password.
 * Once it is deleted, the session ends and the navigator returns to the Welcome screen.
 */
export function DeleteAccountScreen() {
  const navigation = useNavigation<Navigation>();
  const { service, session, signOut } = useAuth();
  const [password, setPassword] = useState("");
  const [passwordError, setPasswordError] = useState<string>();
  const [formError, setFormError] = useState<string>();
  const [deleting, setDeleting] = useState(false);

  const remove = async () => {
    setFormError(undefined);
    if (!password) {
      setPasswordError("Enter your password to confirm.");
      return;
    }
    setPasswordError(undefined);
    if (!session) return;

    setDeleting(true);
    try {
      await service.deleteAccount(session.user, password);
    } catch (error) {
      setDeleting(false);
      if (error instanceof AuthError && error.code === "INVALID_CREDENTIALS") setPasswordError("Password is incorrect.");
      else setFormError(authErrorMessage(error));
      return;
    }
    // The account is gone, so its session is too.
    await signOut();
  };

  return (
    <Page showTabs={false} avoidKeyboard>
      <PageHeader title="Delete account" subtitle="This is permanent" onBack={() => navigation.goBack()} />
      <View style={styles.warning}>
        <Text style={styles.warningTitle}>Before you go</Text>
        <Text style={styles.warningText}>
          Your profile, posts, join requests, matches, and chats are deleted. If you have a match, it is cancelled and the
          other member is told. This cannot be undone.
        </Text>
      </View>
      <Field
        label="Password"
        value={password}
        onChangeText={(value) => {
          setPassword(value);
          setPasswordError(undefined);
        }}
        placeholder="Your password"
        secureTextEntry
        error={passwordError}
      />
      {formError ? (
        <Text accessibilityRole="alert" style={styles.error}>
          {formError}
        </Text>
      ) : null}
      <Button label={deleting ? "Deleting…" : "Delete my account"} onPress={remove} disabled={deleting} />
      <Button label="Keep my account" variant="quiet" onPress={() => navigation.goBack()} disabled={deleting} />
    </Page>
  );
}

const styles = StyleSheet.create({
  warning: { backgroundColor: colors.dangerSoft, borderRadius: radii.md, gap: spacing.sm, marginBottom: spacing.xl, padding: spacing.lg },
  warningTitle: { color: colors.danger, fontSize: typography.label, fontWeight: "800" },
  warningText: { color: colors.danger, fontSize: typography.label, lineHeight: 21 },
  error: { backgroundColor: colors.dangerSoft, borderRadius: radii.md, color: colors.danger, fontSize: typography.label, marginBottom: spacing.lg, padding: spacing.md },
});
