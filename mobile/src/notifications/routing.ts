// Which screen a tapped notification opens (WBS-7.2, FR-18).
// The backend (WBS-7.1) sends `type` and string data fields; chat and request
// notifications carry the `request_id` of the join request, because a chat belongs to it.

import type { RootStackParamList } from "../navigation/types";

export type NotificationRoute =
  | { name: "Requests"; params: RootStackParamList["Requests"] }
  | { name: "Chat"; params: RootStackParamList["Chat"] };

export function routeForNotification(data: Record<string, unknown> | undefined): NotificationRoute | undefined {
  const type = data?.type;
  const requestId = typeof data?.request_id === "string" ? data.request_id : undefined;
  const activityId = typeof data?.activity_id === "string" ? data.activity_id : undefined;
  const chatId = typeof data?.chat_id === "string" ? data.chat_id : undefined;

  switch (type) {
    case "JOIN_REQUEST":
      return { name: "Requests", params: { tab: "Incoming" } };
    case "REQUEST_RESPONSE":
      // Usually an answer to the member's own request. A cancelled match is told to either member,
      // so the post goes along: the Requests screen opens Incoming if it is the member's own post.
      return { name: "Requests", params: { tab: "Sent", ...(activityId ? { activityId } : {}) } };
    case "MESSAGE":
      return requestId
        ? { name: "Chat", params: chatId ? { requestId, chatId } : { requestId } }
        : { name: "Requests", params: undefined };
    default:
      return undefined;
  }
}
