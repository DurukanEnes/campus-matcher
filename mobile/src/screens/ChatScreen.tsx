import { useEffect, useRef, useState } from "react";
import { useNavigation, useRoute } from "@react-navigation/native";
import type { RouteProp } from "@react-navigation/native";
import type { NativeStackNavigationProp } from "@react-navigation/native-stack";
import { ActivityIndicator, AppState, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { useChat, useChatApi, type ChatApi } from "../chat/ChatContext";
import { chatState, firstMessage, formatClock, validateMessage } from "../chat/chatRules";
import { ChatConnection, type ChatView } from "../chat/chatService";
import { Avatar, Button, Page, PageHeader, Tag } from "../components/DesignSystem";
import { Pulse } from "../components/motion";
import { useJoinActivityApi, type JoinActivityApi } from "../joinActivity/JoinActivityContext";
import { usePrototypeData, type Activity, type JoinRequest, type RequestStatus } from "../prototype/PrototypeData";
import { openTab } from "../navigation/openTab";
import type { RootStackParamList } from "../navigation/types";
import { colors, radii, spacing, touchTarget, typography } from "../theme/tokens";

type Navigation = NativeStackNavigationProp<RootStackParamList>;
type ChatRoute = RouteProp<RootStackParamList, "Chat">;

const statusTags: Record<RequestStatus, string> = {
  pending: "PENDING",
  accepted: "MATCHED",
  declined: "DECLINED",
  cancelled: "CANCELLED",
};

type Bubble = { key: string; text: string; mine: boolean; time: string };

export default function ChatScreen({ now = () => new Date() }: { now?: () => Date }) {
  const chatApi = useChatApi();
  const joinApi = useJoinActivityApi();
  const { params } = useRoute<ChatRoute>();
  // The key: a notification can open another chat on this screen, and a draft must not follow it there.
  // WBS-6.2b: with the API the chat uses the chat service; in demo mode it keeps the demo messages.
  if (chatApi && joinApi) return <ApiChat key={params.requestId} chatApi={chatApi} joinApi={joinApi} />;
  return <DemoChat now={now} />;
}

// ---- API mode -------------------------------------------------------------------

const initialView: ChatView = { status: "loading", canWrite: false, messages: [], error: null };

/** One ChatConnection per open chat; it is closed when the screen closes. */
function useChatConnection({ service, meId }: ChatApi, chatId: string | undefined) {
  const [view, setView] = useState<ChatView>(initialView);
  const connection = useRef<ChatConnection | null>(null);

  useEffect(() => {
    if (!chatId) return;
    const chat = new ChatConnection({ chatId: Number(chatId), meId, service, onChange: setView });
    connection.current = chat;
    setView(initialView);
    chat.start();
    const appState = AppState.addEventListener("change", (state) => {
      if (state === "background") chat.pause();
      else if (state === "active") chat.resume();
    });
    return () => {
      appState.remove();
      chat.stop();
      connection.current = null;
    };
  }, [chatId, meId, service]);

  return { view, connection };
}

function readOnlyCopy(request: JoinRequest | undefined): string {
  if (request?.status === "cancelled") return "This match was cancelled. The chat is read-only.";
  if (request?.status === "declined") return "This request was declined. The chat is read-only.";
  return "You can’t send messages in this chat anymore.";
}

function ApiChat({ chatApi, joinApi }: { chatApi: ChatApi; joinApi: JoinActivityApi }) {
  const navigation = useNavigation<Navigation>();
  const { params } = useRoute<ChatRoute>();
  const { incoming, sent, activities, loadIncoming, loadSent } = joinApi;
  const [draft, setDraft] = useState("");
  const [error, setError] = useState<string>();

  // The request may be new (a notification) or its status may have changed: read both lists.
  useEffect(() => {
    loadIncoming();
    loadSent();
  }, [loadIncoming, loadSent]);

  const request = [...incoming.requests, ...sent.requests].find((item) => item.id === params.requestId);
  const activity: Activity | undefined = request ? activities[request.activityId] : undefined;
  const listsLoaded = [incoming.status, sent.status].every((status) => status === "ready" || status === "error");
  const chatId = params.chatId ?? request?.chatId;
  const { view, connection } = useChatConnection(chatApi, chatId);

  // The chat became read-only while open (a cancel or a decline): read the request again,
  // so the notice says why.
  const couldWrite = useRef(false);
  useEffect(() => {
    if (couldWrite.current && !view.canWrite) {
      loadIncoming();
      loadSent();
    }
    couldWrite.current = view.canWrite;
  }, [view.canWrite, loadIncoming, loadSent]);

  if ((!chatId && listsLoaded) || view.status === "ended") return <EndedChat />;
  if (view.status === "unavailable") {
    return <EndedChat title="This chat is no longer available" copy="You can’t open this chat anymore." />;
  }

  const iAmOwner = request?.direction === "incoming";
  const otherName = request ? (iAmOwner ? request.requester : activity?.host ?? "Activity chat") : "Activity chat";
  const otherInitials = (iAmOwner ? request?.initials : activity?.initials) ?? "?";
  const bubbles = view.messages.map<Bubble>((item) => ({
    key: item.key,
    text: item.text,
    mine: item.mine,
    time: item.pending || !item.createdAt ? "Sending…" : formatClock(new Date(item.createdAt)),
  }));
  const canSend = draft.trim().length > 0;
  const loading = !chatId || view.status === "loading";

  const send = () => {
    if (!canSend || !connection.current) return;
    const problem = connection.current.send(draft);
    setError(problem);
    if (!problem) setDraft("");
  };

  let footer: React.ReactNode = null;
  if (view.status === "error") {
    footer = (
      <View style={styles.failed}>
        <Text accessibilityRole="alert" style={styles.error}>
          {view.error}
        </Text>
        <Button label="Try again" variant="secondary" onPress={() => connection.current?.retry()} />
      </View>
    );
  } else if (!loading && !view.canWrite) {
    footer = (
      <>
        {view.error ? (
          <Text accessibilityRole="alert" style={styles.error}>
            {view.error}
          </Text>
        ) : null}
        <ReadOnlyNotice text={readOnlyCopy(request)} />
      </>
    );
  } else if (!loading) {
    footer = (
      <Composer
        draft={draft}
        error={error}
        canSend={canSend}
        sentCount={bubbles.filter((bubble) => bubble.mine).length}
        onChange={(value) => {
          setDraft(value);
          setError(undefined);
        }}
        onSend={send}
      />
    );
  }

  return (
    <ChatLayout
      title={otherName}
      activity={activity}
      status={request?.status}
      otherName={otherName}
      otherInitials={otherInitials}
      bubbles={bubbles}
      loading={loading}
      notice={view.status === "reconnecting" ? "Reconnecting…" : undefined}
      footer={footer}
      onBack={() => navigation.goBack()}
    />
  );
}

// ---- Demo mode (WBS-6.2a) -----------------------------------------------------------

function DemoChat({ now }: { now: () => Date }) {
  const navigation = useNavigation<Navigation>();
  const { params } = useRoute<ChatRoute>();
  const { activities, requests } = usePrototypeData();
  const { sentMessages, addMessage } = useChat();
  const [draft, setDraft] = useState("");
  const [error, setError] = useState<string>();

  const request = requests.find((item) => item.id === params.requestId);
  const activity = activities.find((item) => item.id === request?.activityId);
  const state = chatState(request, activity);

  if (!request || !activity || state === "ended") return <EndedChat />;

  const iAmOwner = request.direction === "incoming";
  const otherName = iAmOwner ? request.requester : activity.host;
  const otherInitials = iAmOwner ? request.initials : activity.initials;
  const bubbles = [firstMessage(request), ...sentMessages(request.id)].map<Bubble>((item) => ({ ...item, key: item.id }));
  const canSend = draft.trim().length > 0;

  const send = () => {
    if (!canSend) return;
    const problem = validateMessage(draft);
    setError(problem);
    if (problem) return;
    addMessage(request.id, draft.trim(), formatClock(now()));
    setDraft("");
  };

  return (
    <ChatLayout
      title={otherName}
      activity={activity}
      status={request.status}
      otherName={otherName}
      otherInitials={otherInitials}
      bubbles={bubbles}
      footer={
        state === "read-only" ? (
          <ReadOnlyNotice text={readOnlyCopy(request)} />
        ) : (
          <Composer
            draft={draft}
            error={error}
            canSend={canSend}
            sentCount={bubbles.filter((bubble) => bubble.mine).length}
            onChange={(value) => {
              setDraft(value);
              setError(undefined);
            }}
            onSend={send}
          />
        )
      }
      onBack={() => navigation.goBack()}
    />
  );
}

// ---- Shared parts -------------------------------------------------------------------

function EndedChat({
  title = "This activity has ended",
  copy = "Activities, requests, and chats are deleted at 23:59 on the planned day.",
}: {
  title?: string;
  copy?: string;
}) {
  const navigation = useNavigation<Navigation>();
  return (
    <Page showTabs={false} scrollable={false}>
      <PageHeader title="Activity chat" onBack={() => navigation.goBack()} />
      <View style={styles.ended}>
        <Text style={styles.endedGlyph}>☾</Text>
        <Text style={styles.endedTitle}>{title}</Text>
        <Text style={styles.endedCopy}>{copy}</Text>
        <Button label="Back to Home" variant="secondary" onPress={() => openTab(navigation, "Home")} />
      </View>
    </Page>
  );
}

function ChatLayout({
  title,
  activity,
  status,
  otherName,
  otherInitials,
  bubbles,
  loading = false,
  notice,
  footer,
  onBack,
}: {
  title: string;
  activity: Activity | undefined;
  status: RequestStatus | undefined;
  otherName: string;
  otherInitials: string;
  bubbles: Bubble[];
  loading?: boolean;
  notice?: string;
  footer: React.ReactNode;
  onBack: () => void;
}) {
  const scroll = useRef<React.ComponentRef<typeof ScrollView>>(null);
  return (
    <Page showTabs={false} scrollable={false} avoidKeyboard>
      <PageHeader title={title} subtitle={activity ? `${activity.category} · ${activity.venue}` : undefined} onBack={onBack} inline />
      {activity ? (
        <View style={styles.activityBanner}>
          <Text style={styles.activityGlyph}>✳</Text>
          <View style={styles.activityText}>
            <Text style={styles.activityTitle}>{activity.date} · {activity.time}</Text>
            <Text style={styles.activitySubtitle}>{activity.venue}</Text>
          </View>
          {status ? <Tag label={statusTags[status]} /> : null}
        </View>
      ) : null}
      <View style={styles.chatNotice}>
        <Text style={styles.noticeGlyph}>◎</Text>
        <Text style={styles.noticeText}>Agree on an exact meeting point here. No location sharing.</Text>
      </View>
      {notice ? (
        <Text accessibilityRole="alert" style={styles.reconnecting}>
          {notice}
        </Text>
      ) : null}
      <ScrollView
        ref={scroll}
        style={styles.messages}
        contentContainerStyle={styles.messageList}
        alwaysBounceVertical
        overScrollMode="always"
        showsVerticalScrollIndicator={false}
        onContentSizeChange={() => scroll.current?.scrollToEnd({ animated: false })}
      >
        {activity ? <Text style={styles.dayDivider}>{activity.date.toUpperCase()}</Text> : null}
        {loading ? <ActivityIndicator accessibilityLabel="Loading messages" color={colors.primary} /> : null}
        {bubbles.map((message) => (
          <View
            key={message.key}
            accessible
            accessibilityLabel={`${message.mine ? "You" : otherName}: ${message.text}`}
            style={[styles.messageRow, message.mine ? styles.mineRow : null]}
          >
            {!message.mine ? <Avatar initials={otherInitials} size={30} tone="lavender" /> : null}
            <View style={[styles.bubble, message.mine ? styles.mineBubble : styles.theirBubble]}>
              <Text style={[styles.messageText, message.mine ? styles.mineText : null]}>{message.text}</Text>
              <Text style={[styles.messageTime, message.mine ? styles.mineTime : null]}>{message.time}</Text>
            </View>
          </View>
        ))}
      </ScrollView>
      {footer}
      <Text style={styles.expiry}>Activity, requests, and chat are cleared at 23:59 on the planned day.</Text>
    </Page>
  );
}

function ReadOnlyNotice({ text }: { text: string }) {
  return (
    <View style={styles.readOnly}>
      <Text style={styles.readOnlyText}>{text}</Text>
    </View>
  );
}

function Composer({
  draft,
  error,
  canSend,
  sentCount,
  onChange,
  onSend,
}: {
  draft: string;
  error: string | undefined;
  canSend: boolean;
  /** The button pulses when this grows: the message is on its way. */
  sentCount: number;
  onChange: (value: string) => void;
  onSend: () => void;
}) {
  const [focused, setFocused] = useState(false);
  return (
    <>
      {error ? (
        <Text accessibilityRole="alert" style={styles.error}>
          {error}
        </Text>
      ) : null}
      <View style={[styles.composer, focused ? styles.composerFocused : null]}>
        <TextInput
          onBlur={() => setFocused(false)}
          onFocus={() => setFocused(true)}
          accessibilityLabel="Chat message"
          onChangeText={onChange}
          onSubmitEditing={onSend}
          placeholder="Write a message…"
          placeholderTextColor={colors.muted}
          returnKeyType="send"
          style={styles.input}
          value={draft}
        />
        <Pulse trigger={sentCount}>
          <Pressable
            accessibilityRole="button"
            accessibilityLabel="Send message"
            accessibilityState={{ disabled: !canSend }}
            disabled={!canSend}
            onPress={onSend}
            style={[styles.sendButton, canSend ? null : styles.sendDisabled]}
          >
            <Text style={styles.sendGlyph}>↑</Text>
          </Pressable>
        </Pulse>
      </View>
    </>
  );
}

const styles = StyleSheet.create({
  activityBanner: { flexDirection: "row", alignItems: "center", gap: spacing.md, padding: spacing.md, borderRadius: radii.md, backgroundColor: colors.primarySoft },
  activityGlyph: { color: colors.primary, fontSize: 22 },
  activityText: { flex: 1 },
  activityTitle: { color: colors.ink, fontSize: typography.label, fontWeight: "700" },
  activitySubtitle: { color: colors.muted, fontSize: typography.caption, marginTop: 3 },
  chatNotice: { flexDirection: "row", alignItems: "center", gap: spacing.sm, paddingVertical: spacing.lg, borderBottomWidth: 1, borderBottomColor: colors.line },
  noticeGlyph: { color: colors.primary, fontSize: 18 },
  noticeText: { flex: 1, color: colors.muted, fontSize: typography.caption },
  messages: { flex: 1, marginTop: spacing.md },
  messageList: { gap: spacing.md, paddingVertical: spacing.md },
  dayDivider: { color: colors.muted, fontSize: typography.caption, fontWeight: "700", letterSpacing: 1.4, textAlign: "center", marginBottom: spacing.sm },
  messageRow: { flexDirection: "row", alignItems: "flex-end", gap: spacing.sm, maxWidth: "88%" },
  mineRow: { alignSelf: "flex-end" },
  bubble: { borderRadius: 18, paddingHorizontal: spacing.lg, paddingVertical: spacing.md },
  mineBubble: { backgroundColor: colors.primary, borderBottomRightRadius: 5 },
  theirBubble: { backgroundColor: colors.surface, borderBottomLeftRadius: 5, borderWidth: 1, borderColor: colors.line },
  messageText: { color: colors.ink, fontSize: typography.label, lineHeight: 20 },
  mineText: { color: colors.surface },
  messageTime: { color: colors.muted, fontSize: typography.caption, textAlign: "right", marginTop: spacing.xs },
  mineTime: { color: colors.onPrimaryMuted },
  error: { color: colors.danger, fontSize: typography.caption, marginBottom: spacing.sm },
  composer: { flexDirection: "row", alignItems: "center", gap: spacing.sm, padding: spacing.sm, paddingLeft: spacing.lg, borderWidth: 1, borderColor: colors.line, borderRadius: radii.pill, backgroundColor: colors.surface },
  composerFocused: { borderColor: colors.primary, boxShadow: `0px 0px 0px 3px ${colors.primaryTint}` },
  input: { flex: 1, color: colors.ink, fontSize: typography.label, paddingVertical: spacing.sm },
  sendButton: { width: touchTarget, height: touchTarget, borderRadius: touchTarget / 2, backgroundColor: colors.primary, alignItems: "center", justifyContent: "center" },
  sendDisabled: { opacity: 0.4 },
  sendGlyph: { color: colors.surface, fontSize: 20, fontWeight: "700", marginTop: -2 },
  expiry: { color: colors.muted, fontSize: typography.caption, lineHeight: 17, textAlign: "center", paddingTop: spacing.md },
  reconnecting: { color: colors.muted, fontSize: typography.caption, textAlign: "center", paddingTop: spacing.sm },
  failed: { gap: spacing.sm, alignItems: "center" },
  readOnly: { padding: spacing.lg, borderRadius: radii.md, backgroundColor: colors.dangerSoft },
  readOnlyText: { color: colors.danger, fontSize: typography.label, textAlign: "center" },
  ended: { flex: 1, alignItems: "center", justifyContent: "center", gap: spacing.md, paddingHorizontal: spacing.xl },
  endedGlyph: { color: colors.primary, fontSize: 46 },
  endedTitle: { color: colors.ink, fontSize: typography.heading, fontWeight: "800", textAlign: "center" },
  endedCopy: { color: colors.muted, fontSize: typography.label, lineHeight: 20, textAlign: "center", marginBottom: spacing.md },
});
