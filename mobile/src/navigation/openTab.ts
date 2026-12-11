import type { NavigationProp } from "@react-navigation/native";
import type { RootStackParamList } from "./types";

type TabScreen = "Home" | "ActivityFeed" | "Requests" | "Profile";

/**
 * Opens one of the tab screens. If it is already open further back, the app goes back to it
 * instead of adding another copy, so the back button doesn't walk through every tab visited.
 */
export function openTab(navigation: Pick<NavigationProp<RootStackParamList>, "navigate">, tab: TabScreen) {
  navigation.navigate(tab, undefined, { pop: true });
}
