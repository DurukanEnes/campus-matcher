import { useState } from "react";
import { useNavigation, useRoute, type RouteProp } from "@react-navigation/native";
import type { NativeStackNavigationProp } from "@react-navigation/native-stack";
import { StyleSheet, Text, View } from "react-native";
import { useAuth } from "../auth/AuthContext";
import { AuthError, type AuthErrorCode } from "../auth/types";
import {
  isItuEmail,
  isValidPassword,
  normalizeEmail,
  PASSWORD_RULE,
  validateLogin,
  validateRegistration,
  validateVerificationCode,
  type FieldErrors,
  type LoginInput,
  type RegistrationInput,
} from "../auth/validation";
import { Button, Field, Page, PageHeader, TextAction } from "../components/DesignSystem";
import { dateTimeLabel } from "../moderation/moderationService";
import type { RootStackParamList } from "../navigation/types";
import { colors, radii, spacing, typography } from "../theme/tokens";

type Navigation = NativeStackNavigationProp<RootStackParamList>;

const unexpectedError = "Something went wrong. Please try again.";

// NFR-09: every message says what went wrong and how to go on.
const errorMessages: Record<AuthErrorCode, string> = {
  INVALID_EMAIL_DOMAIN: "Only @itu.edu.tr addresses can register.",
  WEAK_PASSWORD: PASSWORD_RULE,
  EMAIL_TAKEN: "An account with this e-mail already exists. Log in instead.",
  EMAIL_UNAVAILABLE: "We couldn't send the code right now. Try again in a few minutes.",
  INVALID_CODE: "The code is wrong or expired. Use the latest code or request a new one.",
  CODE_EXPIRED: "This code has expired. Request a new code.",
  TOO_MANY_ATTEMPTS: "Too many wrong codes. Request a new code.",
  CODE_RATE_LIMITED: "Wait a minute before requesting another code.",
  INVALID_CREDENTIALS: "E-mail or password is wrong.",
  LOGIN_LOCKED: "Too many failed logins. Try again in 15 minutes, or reset your password.",
  RATE_LIMITED: "Too many requests. Wait a moment and try again.",
  REGISTRATION_CHANGED: "This address was registered again with another password. Go back and register once more.",
  EMAIL_NOT_VERIFIED: "Verify your e-mail before logging in.",
  ACCOUNT_SUSPENDED: "This account is suspended. You can log in again when the suspension ends.",
  SESSION_EXPIRED: "Your session has ended. Log in again.",
  NETWORK_ERROR: "Can't reach CampusMatcher. Check your connection and try again.",
  UNKNOWN: unexpectedError,
};

function errorCode(error: unknown): AuthErrorCode | undefined {
  return error instanceof AuthError ? error.code : undefined;
}

/** The message for an authentication error, with the wait time when the server sends one. */
export function authErrorMessage(error: unknown): string {
  if (!(error instanceof AuthError)) return unexpectedError;
  const wait = error.retryAfterSeconds;
  if (error.code === "CODE_RATE_LIMITED" && wait) {
    if (wait > 120) return `Too many codes were requested. Wait ${Math.ceil(wait / 60)} minutes before requesting another code.`;
    return `Wait ${wait} seconds before requesting another code.`;
  }
  if (error.code === "LOGIN_LOCKED" && wait) {
    const minutes = Math.ceil(wait / 60);
    return `Too many failed logins. Try again in ${minutes} ${minutes === 1 ? "minute" : "minutes"}, or reset your password.`;
  }
  if (error.code === "ACCOUNT_SUSPENDED" && error.suspendedUntil) {
    return `This account is suspended until ${dateTimeLabel(error.suspendedUntil)}. You can log in again after that.`;
  }
  if (error.code === "ACCOUNT_SUSPENDED" && error.suspendedUntil === null) return "This account is suspended permanently.";
  if (error.code === "RATE_LIMITED" && wait) return `Too many requests. Wait ${wait} seconds and try again.`;
  return errorMessages[error.code];
}

const messageFor = authErrorMessage;

const goHome = (navigation: Navigation) => navigation.reset({ index: 0, routes: [{ name: "Home" }] });

/** FR-01: the rule is shown before it is broken; an error under the field replaces it. */
function PasswordHint({ hidden }: { hidden: boolean }) {
  return hidden ? null : <Text style={styles.hint}>{PASSWORD_RULE}</Text>;
}

function FormMessage({ text, tone = "error" }: { text?: string; tone?: "error" | "info" }) {
  if (!text) return null;
  return (
    <Text accessibilityRole="alert" style={[styles.message, tone === "error" ? styles.messageError : styles.messageInfo]}>
      {text}
    </Text>
  );
}

export function RegisterScreen() {
  const navigation = useNavigation<Navigation>();
  const { service } = useAuth();
  const [form, setForm] = useState<RegistrationInput>({ displayName: "", email: "", password: "" });
  const [errors, setErrors] = useState<FieldErrors<RegistrationInput>>({});
  const [formError, setFormError] = useState<string>();
  const [submitting, setSubmitting] = useState(false);

  const update = (key: keyof RegistrationInput) => (value: string) => setForm((current) => ({ ...current, [key]: value }));

  const submit = async () => {
    const fieldErrors = validateRegistration(form);
    setErrors(fieldErrors);
    setFormError(undefined);
    if (Object.keys(fieldErrors).length > 0) return;

    setSubmitting(true);
    try {
      const { email } = await service.register({ ...form, email: normalizeEmail(form.email) });
      navigation.navigate("VerifyEmail", { email, password: form.password });
    } catch (error) {
      const code = errorCode(error);
      if (code === "INVALID_EMAIL_DOMAIN" || code === "EMAIL_TAKEN") setErrors({ email: errorMessages[code] });
      else if (code === "WEAK_PASSWORD") setErrors({ password: errorMessages[code] });
      else setFormError(messageFor(error));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Page showTabs={false} avoidKeyboard>
      <PageHeader title="Join the campus" subtitle="Create your member account" onBack={() => navigation.goBack()} />
      <Text style={styles.note}>CampusMatcher is open to İTÜ students and staff with an @itu.edu.tr address.</Text>
      <Field label="Your name" value={form.displayName} onChangeText={update("displayName")} placeholder="How should we call you?" error={errors.displayName} />
      <Field label="İTÜ e-mail" value={form.email} onChangeText={update("email")} placeholder="name@itu.edu.tr" keyboardType="email-address" error={errors.email} />
      <Field label="Password" value={form.password} onChangeText={update("password")} placeholder="At least 8 characters" secureTextEntry error={errors.password} />
      <PasswordHint hidden={Boolean(errors.password)} />
      <FormMessage text={formError} />
      <Button label={submitting ? "Creating account…" : "Continue to verification"} onPress={submit} loading={submitting} />
      <View style={styles.switch}>
        <TextAction role="link" label="Already have an account? Log in" onPress={() => navigation.navigate("Login")} />
      </View>
    </Page>
  );
}

export function VerifyEmailScreen() {
  const navigation = useNavigation<Navigation>();
  const { params } = useRoute<RouteProp<RootStackParamList, "VerifyEmail">>();
  const { service, signIn } = useAuth();
  const [code, setCode] = useState("");
  const [codeError, setCodeError] = useState<string>();
  const [info, setInfo] = useState<string>();
  const [submitting, setSubmitting] = useState(false);

  const verify = async () => {
    const error = validateVerificationCode(code);
    setCodeError(error);
    setInfo(undefined);
    if (error) return;

    setSubmitting(true);
    try {
      signIn(await service.verifyEmail(params.email, code.trim(), params.password));
      goHome(navigation);
    } catch (verifyError) {
      setCodeError(messageFor(verifyError));
    } finally {
      setSubmitting(false);
    }
  };

  const resend = async () => {
    setCodeError(undefined);
    try {
      await service.resendCode(params.email);
      setInfo("A new code is on its way. The previous code no longer works.");
    } catch (resendError) {
      setCodeError(messageFor(resendError));
    }
  };

  return (
    <Page showTabs={false} avoidKeyboard>
      <PageHeader title="Check your inbox" subtitle="One quick step, then you’re in" onBack={() => navigation.goBack()} />
      <Text style={styles.verifyIcon}>✉</Text>
      <Text style={styles.note}>We sent a six-digit verification code to {params.email}.</Text>
      <Field label="Verification code" value={code} onChangeText={setCode} placeholder="000000" keyboardType="number-pad" code error={codeError} />
      <FormMessage text={info} tone="info" />
      <Button label={submitting ? "Verifying…" : "Verify and continue"} onPress={verify} loading={submitting} />
      <Button label="Resend code" variant="quiet" onPress={resend} disabled={submitting} />
    </Page>
  );
}

export function LoginScreen() {
  const navigation = useNavigation<Navigation>();
  const { params } = useRoute<RouteProp<RootStackParamList, "Login">>();
  const { mode, service, signIn } = useAuth();
  const [form, setForm] = useState<LoginInput>({ email: params?.email ?? "", password: "" });
  const [errors, setErrors] = useState<FieldErrors<LoginInput>>({});
  const [formError, setFormError] = useState<string>();
  const [unverified, setUnverified] = useState<{ email: string; password: string }>();
  const [locked, setLocked] = useState(false);
  const [info, setInfo] = useState(
    params?.passwordReset ? "Your password was changed. Log in with your new password." : undefined,
  );
  const forgotPassword = () =>
    navigation.navigate("ForgotPassword", form.email.trim() ? { email: normalizeEmail(form.email) } : undefined);
  const [submitting, setSubmitting] = useState(false);

  const update = (key: keyof LoginInput) => (value: string) => setForm((current) => ({ ...current, [key]: value }));

  const submit = async () => {
    const fieldErrors = validateLogin(form);
    setErrors(fieldErrors);
    setFormError(undefined);
    setUnverified(undefined);
    setLocked(false);
    setInfo(undefined);
    if (Object.keys(fieldErrors).length > 0) return;

    const email = normalizeEmail(form.email);
    setSubmitting(true);
    try {
      signIn(await service.login(email, form.password));
      goHome(navigation);
    } catch (error) {
      setFormError(messageFor(error));
      if (errorCode(error) === "EMAIL_NOT_VERIFIED") setUnverified({ email, password: form.password });
      if (errorCode(error) === "LOGIN_LOCKED") setLocked(true);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Page showTabs={false} avoidKeyboard>
      <PageHeader title="Welcome back" subtitle="Pick up where campus left you" onBack={() => navigation.goBack()} />
      <Field label="İTÜ e-mail" value={form.email} onChangeText={update("email")} placeholder="name@itu.edu.tr" keyboardType="email-address" error={errors.email} />
      <Field label="Password" value={form.password} onChangeText={update("password")} placeholder="Your password" secureTextEntry error={errors.password} />
      <View style={styles.forgot}>
        <TextAction role="link" label="Forgot your password?" onPress={() => void forgotPassword()} />
      </View>
      <FormMessage text={info} tone="info" />
      <FormMessage text={formError} />
      {locked ? <Button label="Reset password" variant="secondary" onPress={forgotPassword} /> : null}
      {unverified ? (
        <Button label="Enter verification code" variant="secondary" onPress={() => navigation.navigate("VerifyEmail", unverified)} />
      ) : null}
      <Button label={submitting ? "Logging in…" : "Log in"} onPress={submit} loading={submitting} />
      <View style={styles.switch}>
        <TextAction role="link" label="New to CampusMatcher? Create an account" onPress={() => navigation.navigate("Register")} />
      </View>
      {mode === "demo" ? (
        <Text style={styles.disclaimer}>Demo mode · no server is set up, so try demo@itu.edu.tr / campus123.</Text>
      ) : null}
    </Page>
  );
}

/** FR-24, step 1: the member asks for a reset code. */
export function ForgotPasswordScreen() {
  const navigation = useNavigation<Navigation>();
  const { params } = useRoute<RouteProp<RootStackParamList, "ForgotPassword">>();
  const { service } = useAuth();
  const [email, setEmail] = useState(params?.email ?? "");
  const [emailError, setEmailError] = useState<string>();
  const [formError, setFormError] = useState<string>();
  const [submitting, setSubmitting] = useState(false);

  const submit = async () => {
    const error = isItuEmail(email) ? undefined : "Enter your @itu.edu.tr address.";
    setEmailError(error);
    setFormError(undefined);
    if (error) return;

    const normalized = normalizeEmail(email);
    setSubmitting(true);
    try {
      await service.requestPasswordReset(normalized);
      navigation.navigate("ResetPassword", { email: normalized });
    } catch (requestError) {
      setFormError(messageFor(requestError));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Page showTabs={false} avoidKeyboard>
      <PageHeader title="Forgot your password?" subtitle="We’ll send you a reset code" onBack={() => navigation.goBack()} />
      <Text style={styles.note}>Enter the @itu.edu.tr address of your account. A six-digit code will be sent to it.</Text>
      <Field label="İTÜ e-mail" value={email} onChangeText={setEmail} placeholder="name@itu.edu.tr" keyboardType="email-address" error={emailError} />
      <FormMessage text={formError} />
      <Button label={submitting ? "Sending…" : "Send reset code"} onPress={submit} loading={submitting} />
    </Page>
  );
}

/** FR-24, step 2: the code and the new password. A reset ends every session (FR-24), then signs in here (UC-15). */
export function ResetPasswordScreen() {
  const navigation = useNavigation<Navigation>();
  const { params } = useRoute<RouteProp<RootStackParamList, "ResetPassword">>();
  const { service, signIn } = useAuth();
  const [code, setCode] = useState("");
  const [password, setPassword] = useState("");
  const [errors, setErrors] = useState<{ code?: string; password?: string }>({});
  const [formError, setFormError] = useState<string>();
  const [info, setInfo] = useState<string>();
  const [submitting, setSubmitting] = useState(false);

  const submit = async () => {
    const fieldErrors = {
      code: validateVerificationCode(code),
      password: isValidPassword(password) ? undefined : PASSWORD_RULE,
    };
    setErrors(fieldErrors);
    setFormError(undefined);
    setInfo(undefined);
    if (fieldErrors.code || fieldErrors.password) return;

    setSubmitting(true);
    try {
      await service.confirmPasswordReset(params.email, code.trim(), password);
      try {
        signIn(await service.login(params.email, password));
        goHome(navigation);
      } catch {
        // The password is changed already, so the member logs in with it.
        navigation.navigate("Login", { email: params.email, passwordReset: true });
      }
    } catch (resetError) {
      const failure = errorCode(resetError);
      if (failure === "WEAK_PASSWORD") setErrors({ password: errorMessages[failure] });
      else if (failure === "INVALID_CODE" || failure === "CODE_EXPIRED" || failure === "TOO_MANY_ATTEMPTS") {
        setErrors({ code: errorMessages[failure] });
      } else setFormError(messageFor(resetError));
    } finally {
      setSubmitting(false);
    }
  };

  const resend = async () => {
    setFormError(undefined);
    setErrors((current) => ({ ...current, code: undefined }));
    try {
      await service.requestPasswordReset(params.email);
      setInfo("A new code is on its way. The previous code no longer works.");
    } catch (resendError) {
      setFormError(messageFor(resendError));
    }
  };

  return (
    <Page showTabs={false} avoidKeyboard>
      <PageHeader title="Set a new password" subtitle="Use the code from your inbox" onBack={() => navigation.goBack()} />
      <Text style={styles.note}>If {params.email} has an account, we sent a six-digit code to it.</Text>
      <Field label="Reset code" value={code} onChangeText={setCode} placeholder="000000" keyboardType="number-pad" code error={errors.code} />
      <Field label="New password" value={password} onChangeText={setPassword} placeholder="At least 8 characters" secureTextEntry error={errors.password} />
      <PasswordHint hidden={Boolean(errors.password)} />
      <Text style={styles.hint}>You’ll be signed out on every other device.</Text>
      <FormMessage text={info} tone="info" />
      <FormMessage text={formError} />
      <Button label={submitting ? "Saving…" : "Set new password"} onPress={submit} loading={submitting} />
      <Button label="Send a new code" variant="quiet" onPress={resend} disabled={submitting} />
    </Page>
  );
}

const styles = StyleSheet.create({
  hint: { color: colors.muted, fontSize: typography.caption, lineHeight: 18, marginTop: -spacing.sm, marginBottom: spacing.lg },
  forgot: { alignItems: "flex-end", marginTop: -spacing.md, marginBottom: spacing.sm },
  note: { color: colors.muted, fontSize: typography.label, lineHeight: 21, marginBottom: spacing.xl },
  switch: { alignItems: "center", marginTop: spacing.md },
  verifyIcon: { color: colors.primary, fontSize: 46, marginVertical: spacing.xl },
  disclaimer: { color: colors.muted, fontSize: typography.caption, textAlign: "center", marginTop: spacing.lg },
  message: { borderRadius: radii.md, fontSize: typography.label, marginBottom: spacing.lg, padding: spacing.md },
  messageError: { backgroundColor: colors.dangerSoft, color: colors.danger },
  messageInfo: { backgroundColor: colors.primarySoft, color: colors.primary },
});
