// expo-notifications adapter (Expo SDK 58). Remote push needs a development build:
// in Expo Go the token request fails, and registration reports "failed" without breaking the app.

import * as Device from "expo-device";
import * as Notifications from "expo-notifications";
import { Platform } from "react-native";
import { apiClient } from "../api/client";
import { addSignOutTask } from "../auth/AuthContext";
import type { NotificationSource } from "./hooks";
import { removeTokenAtSignOut, type PushRegistrationDeps } from "./registration";

/** Shows notifications that arrive while the app is open. Called once at startup. */
export function showNotificationsInForeground() {
  Notifications.setNotificationHandler({
    handleNotification: async () => ({
      shouldShowBanner: true,
      shouldShowList: true,
      shouldPlaySound: true,
      shouldSetBadge: false,
    }),
  });
}

let cancelRemoval: (() => void) | undefined;

/** The logout waits for the removal, so a sleeping server must not hold the sign-out for a minute. */
export const REMOVE_TOKEN_TIMEOUT_MS = 10000;

/** The ending session's token is sent explicitly: the app has already forgotten the session. */
async function removeToken(token: string, accessToken: string): Promise<void> {
  await apiClient.delete(`/notifications/device-tokens/${encodeURIComponent(token)}`, {
    headers: { Authorization: `Bearer ${accessToken}` },
    timeout: REMOVE_TOKEN_TIMEOUT_MS,
  });
}

export const expoPushDeps: PushRegistrationDeps = {
  isDevice: Device.isDevice,
  platform: Platform.OS,
  createAndroidChannel: async () => {
    await Notifications.setNotificationChannelAsync("default", {
      name: "CampusMatcher",
      importance: Notifications.AndroidImportance.DEFAULT,
    });
  },
  requestPermission: async () => {
    const current = await Notifications.getPermissionsAsync();
    if (current.granted) return true;
    return (await Notifications.requestPermissionsAsync()).granted;
  },
  getDeviceToken: async () => String((await Notifications.getDevicePushTokenAsync()).data),
  sendToken: async (token, platform) => {
    await apiClient.post("/notifications/device-tokens", { token, platform });
  },
  onRegistered: (token) => {
    cancelRemoval?.();
    cancelRemoval = removeTokenAtSignOut(token, removeToken, addSignOutTask);
  },
};

const dataOf = (response: Notifications.NotificationResponse | null | undefined) =>
  response?.notification.request.content.data ?? undefined;

/** Expo keeps the last tap, so signing in again would open it once more. */
function forgetTap() {
  try {
    Notifications.clearLastNotificationResponse();
  } catch {
    // Not available on this platform; the tap itself must still open its screen.
  }
}

export const expoNotificationSource: NotificationSource = {
  getInitialData: async () => {
    const data = dataOf(await Notifications.getLastNotificationResponseAsync());
    forgetTap();
    return data;
  },
  subscribe: (onTap) => {
    const subscription = Notifications.addNotificationResponseReceivedListener((response) => {
      forgetTap();
      onTap(dataOf(response));
    });
    return () => subscription.remove();
  },
};
