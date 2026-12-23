import { useCallback, useEffect, useImperativeHandle, useRef, type Ref } from "react";
import type { NavigationContainerRefWithCurrent } from "@react-navigation/native";
import { useAuth } from "../auth/AuthContext";
import type { RootStackParamList } from "../navigation/types";
import { expoNotificationSource, expoPushDeps, showNotificationsInForeground } from "./expoNotifications";
import { useNotificationNavigation, usePushRegistration } from "./hooks";
import { registerForPushNotifications } from "./registration";
import type { NotificationRoute } from "./routing";

export type PushNotificationsHandle = { onNavigationReady: () => void };

function open(navigation: NavigationContainerRefWithCurrent<RootStackParamList>, route: NotificationRoute) {
  if (route.name === "Chat") navigation.navigate("Chat", route.params);
  else navigation.navigate("Requests", route.params);
}

/**
 * Registers the device token after sign-in and opens the related screen when a
 * notification is tapped. A tap that arrives before navigation is ready (the app was
 * started by the notification) is kept and opened in onNavigationReady. A tap while
 * signed out opens the login; the screen follows after the sign-in (UC-10 A1).
 */
export function PushNotifications({
  navigation,
  ref,
}: {
  navigation: NavigationContainerRefWithCurrent<RootStackParamList>;
  ref?: Ref<PushNotificationsHandle>;
}) {
  const { session } = useAuth();
  const pending = useRef<NotificationRoute>(undefined);
  const signedIn = useRef(session !== null);
  signedIn.current = session !== null;

  useEffect(showNotificationsInForeground, []);

  const openPending = useCallback(() => {
    if (!pending.current || !navigation.isReady()) return;
    // Requests and chats belong to a member, so the route waits for the sign-in.
    if (!signedIn.current) {
      navigation.navigate("Login");
      return;
    }
    const route = pending.current;
    pending.current = undefined;
    open(navigation, route);
  }, [navigation]);

  const navigate = useCallback(
    (name: NotificationRoute["name"], params: NotificationRoute["params"]) => {
      pending.current = { name, params } as NotificationRoute;
      openPending();
    },
    [openPending],
  );

  useImperativeHandle(ref, () => ({ onNavigationReady: openPending }), [openPending]);

  // After the sign-in: the login screen has already gone to Home, so the screen opens on top of it.
  const isSignedIn = session !== null;
  useEffect(() => {
    if (isSignedIn) openPending();
  }, [isSignedIn, openPending]);

  useNotificationNavigation(expoNotificationSource, navigate);
  usePushRegistration(session !== null, () => registerForPushNotifications(expoPushDeps));
  return null;
}
