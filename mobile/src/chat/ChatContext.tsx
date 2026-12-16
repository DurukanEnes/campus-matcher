import { createContext, useContext, useMemo, useRef, useState, type PropsWithChildren } from "react";
import { useAuth } from "../auth/AuthContext";
import type { ChatMessage } from "./chatRules";
import { createChatService, type ChatService } from "./chatService";

// Demo mode: the messages sent in the app, kept per join request while the app runs (WBS-6.2a).
// API mode: the chat service of WBS-6.1 (WBS-6.2b); see ChatApiProvider below.

type ChatContextValue = {
  sentMessages: (requestId: string) => ChatMessage[];
  addMessage: (requestId: string, text: string, time: string) => void;
};

const ChatContext = createContext<ChatContextValue | null>(null);

const noMessages: ChatMessage[] = [];

export function ChatProvider({ children }: PropsWithChildren) {
  const [messages, setMessages] = useState<Record<string, ChatMessage[]>>({});
  const nextId = useRef(1);

  const value = useMemo<ChatContextValue>(
    () => ({
      sentMessages: (requestId) => messages[requestId] ?? noMessages,
      addMessage: (requestId, text, time) => {
        const message = { id: `message-${nextId.current++}`, text, mine: true, time };
        setMessages((current) => ({ ...current, [requestId]: [...(current[requestId] ?? []), message] }));
      },
    }),
    [messages],
  );

  return <ChatContext.Provider value={value}>{children}</ChatContext.Provider>;
}

export function useChat(): ChatContextValue {
  const value = useContext(ChatContext);
  if (!value) throw new Error("useChat must be used inside a ChatProvider");
  return value;
}

// ---- API mode -----------------------------------------------------------------

export type ChatApi = {
  service: ChatService;
  /** The signed-in member's id, to tell their own messages apart. */
  meId: number;
};

const ChatApiContext = createContext<ChatApi | null>(null);

export function ChatApiProvider({ value, children }: PropsWithChildren<{ value: ChatApi }>) {
  return <ChatApiContext.Provider value={value}>{children}</ChatApiContext.Provider>;
}

/** In API mode with a signed-in member, the chat screen uses the chat service. */
export function SessionChatApiProvider({ children }: PropsWithChildren) {
  const { mode, session } = useAuth();
  const service = useMemo(() => createChatService(), []);
  const userId = session?.user.id;
  const value = useMemo(() => (userId !== undefined ? { service, meId: userId } : null), [service, userId]);
  if (mode !== "api" || !value) return <>{children}</>;
  return <ChatApiProvider value={value}>{children}</ChatApiProvider>;
}

/** The chat service, or null in demo mode (the screen then uses the demo messages). */
export function useChatApi(): ChatApi | null {
  return useContext(ChatApiContext);
}
