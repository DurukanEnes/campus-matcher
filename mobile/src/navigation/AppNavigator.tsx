import { createNavigationContainerRef, NavigationContainer } from "@react-navigation/native";
import { createNativeStackNavigator } from "@react-navigation/native-stack";
import { useEffect, useRef } from "react";
import { ActivityIndicator, StyleSheet, Text, View } from "react-native";
import { AuthProvider, useAuth } from "../auth/AuthContext";
import type { SessionStore } from "../auth/sessionStore";
import type { AuthService } from "../auth/types";
import { ChatProvider, SessionChatApiProvider } from "../chat/ChatContext";
import { PushNotifications, type PushNotificationsHandle } from "../notifications/PushNotifications";
import { PrototypeProvider } from "../prototype/PrototypeData";
import { SessionProfileProvider } from "../profile/SessionProfileProvider";
import { SessionJoinActivityProvider } from "../joinActivity/SessionJoinActivityProvider";
import { SessionModerationProvider } from "../moderation/ModerationContext";
import ActivityDetailScreen from "../screens/ActivityDetailScreen";
import ActivityFeedScreen from "../screens/ActivityFeedScreen";
import ChatScreen from "../screens/ChatScreen";
import CreateActivityScreen from "../screens/CreateActivityScreen";
import HomeScreen from "../screens/HomeScreen";
import RequestsScreen from "../screens/RequestsScreen";
import ReportScreen from "../screens/ReportScreen";
import { EditProfileScreen, ProfileScreen } from "../screens/ProfileScreens";
import { AdminReportsScreen, MemberProfileScreen, SafetyScreen } from "../screens/ModerationScreens";
import { DeleteAccountScreen } from "../screens/AccountScreens";
import { ForgotPasswordScreen, LoginScreen, RegisterScreen, ResetPasswordScreen, VerifyEmailScreen } from "../screens/AuthScreens";
import WelcomeScreen from "../screens/WelcomeScreen";
import type { RootStackParamList } from "./types";
import { colors, spacing, typography } from "../theme/tokens";

const Stack = createNativeStackNavigator<RootStackParamList>();
const navigationRef = createNavigationContainerRef<RootStackParamList>();

type AppNavigatorProps = {
  /** For tests; the app uses the setup chosen by EXPO_PUBLIC_API_URL. */
  authService?: AuthService;
  sessionStore?: SessionStore;
};

export default function AppNavigator({ authService, sessionStore }: AppNavigatorProps = {}) {
  return (
    <AuthProvider service={authService} store={sessionStore}>
      <PrototypeProvider>
        <SessionProfileProvider>
          <SessionJoinActivityProvider>
            <SessionModerationProvider>
              <ChatProvider>
                <SessionChatApiProvider>
                  <RootNavigator />
                </SessionChatApiProvider>
              </ChatProvider>
            </SessionModerationProvider>
          </SessionJoinActivityProvider>
        </SessionProfileProvider>
      </PrototypeProvider>
    </AuthProvider>
  );
}

/** Shown while the stored session is checked at launch (FR-03). */
function LaunchScreen() {
  return (
    <View style={styles.launch} accessibilityLabel="Signing you in">
      <Text style={styles.brand}>CampusMatcher</Text>
      <ActivityIndicator color={colors.primary} />
    </View>
  );
}

function RootNavigator() {
  const push = useRef<PushNotificationsHandle>(null);
  const { status, session } = useAuth();
  const signedIn = session !== null;

  // After sign-out, or when the session ends, the member goes back to the Welcome screen.
  const wasSignedIn = useRef(signedIn);
  useEffect(() => {
    if (wasSignedIn.current && !signedIn && navigationRef.isReady()) {
      navigationRef.reset({ index: 0, routes: [{ name: "Welcome" }] });
    }
    wasSignedIn.current = signedIn;
  }, [signedIn]);

  if (status === "restoring") return <LaunchScreen />;

  return (
    <>
      <PushNotifications navigation={navigationRef} ref={push} />
      <NavigationContainer ref={navigationRef} onReady={() => push.current?.onNavigationReady()}>
        <Stack.Navigator
          initialRouteName={signedIn ? "Home" : "Welcome"}
          screenOptions={{
            headerShown: false,
            contentStyle: { backgroundColor: colors.canvas },
            animation: "slide_from_right",
          }}
        >
          <Stack.Screen name="Welcome" component={WelcomeScreen} />
          <Stack.Screen name="Register" component={RegisterScreen} />
          <Stack.Screen name="VerifyEmail" component={VerifyEmailScreen} />
          <Stack.Screen name="Login" component={LoginScreen} />
          <Stack.Screen name="ForgotPassword" component={ForgotPasswordScreen} />
          <Stack.Screen name="ResetPassword" component={ResetPasswordScreen} />
          <Stack.Screen name="Home" component={HomeScreen} />
          <Stack.Screen name="ActivityFeed" component={ActivityFeedScreen} />
          <Stack.Screen name="ActivityDetail" component={ActivityDetailScreen} />
          <Stack.Screen name="CreateActivity" component={CreateActivityScreen} />
          <Stack.Screen name="Requests" component={RequestsScreen} />
          <Stack.Screen name="Chat" component={ChatScreen} />
          <Stack.Screen name="Report" component={ReportScreen} />
          <Stack.Screen name="Profile" component={ProfileScreen} />
          <Stack.Screen name="EditProfile" component={EditProfileScreen} />
          <Stack.Screen name="DeleteAccount" component={DeleteAccountScreen} />
          <Stack.Screen name="Safety" component={SafetyScreen} />
          <Stack.Screen name="AdminReports" component={AdminReportsScreen} />
          <Stack.Screen name="MemberProfile" component={MemberProfileScreen} />
        </Stack.Navigator>
      </NavigationContainer>
    </>
  );
}

const styles = StyleSheet.create({
  launch: { alignItems: "center", backgroundColor: colors.canvas, flex: 1, gap: spacing.lg, justifyContent: "center" },
  brand: { color: colors.primary, fontSize: typography.title, fontWeight: "800" },
});
