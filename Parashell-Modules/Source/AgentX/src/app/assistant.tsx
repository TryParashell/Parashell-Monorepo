"use client";

import { useState, useCallback, useMemo } from "react";
import { AssistantRuntimeProvider } from "@assistant-ui/react";
import {
  useChatRuntime,
  AssistantChatTransport,
} from "@assistant-ui/react-ai-sdk";
import { lastAssistantMessageIsCompleteWithToolCalls } from "ai";
import type { UIMessage } from "ai";
import { Thread } from "@/components/assistant-ui/thread";
import { ChatHistory } from "@/components/assistant-ui/chat-history";
import type { ChatHistoryEntry } from "@/lib/chat-history";
import { ModelProvider, useModel } from "@/lib/model-context";

interface ChatSessionProps {
  sessionKey: string;
  initialMessages: UIMessage[];
  restoredChat: ChatHistoryEntry | null;
  onRestoredChatConsumed: () => void;
  onOpenHistory: () => void;
  onNewChat: () => void;
}

function ChatSession({
  sessionKey,
  initialMessages,
  restoredChat,
  onRestoredChatConsumed,
  onOpenHistory,
  onNewChat,
}: ChatSessionProps) {
  const { modelRef } = useModel();

  const transport = useMemo(
    () =>
      new AssistantChatTransport({
        api: "/api/chat",
        body: new Proxy(
          {},
          {
            get(_, prop) {
              if (prop === "model") return modelRef.current;
              return undefined;
            },
            ownKeys() {
              return ["model"];
            },
            getOwnPropertyDescriptor(_, prop) {
              if (prop === "model") {
                return {
                  configurable: true,
                  enumerable: true,
                  value: modelRef.current,
                };
              }
              return undefined;
            },
          },
        ),
      }),
    [modelRef],
  );

  const runtime = useChatRuntime({
    sendAutomaticallyWhen: lastAssistantMessageIsCompleteWithToolCalls,
    transport,
    messages: initialMessages.length > 0 ? initialMessages : undefined,
  });

  return (
    <AssistantRuntimeProvider runtime={runtime}>
      <Thread
        key={sessionKey}
        onOpenHistory={onOpenHistory}
        onNewChat={onNewChat}
        restoredChat={restoredChat}
        onRestoredChatConsumed={onRestoredChatConsumed}
      />
    </AssistantRuntimeProvider>
  );
}

export const Assistant = () => {
  const [view, setView] = useState<"chat" | "history">("chat");
  const [sessionKey, setSessionKey] = useState(() => `session-${Date.now()}`);
  const [initialMessages, setInitialMessages] = useState<UIMessage[]>([]);
  const [restoredChat, setRestoredChat] = useState<ChatHistoryEntry | null>(
    null,
  );

  const openHistory = useCallback(() => {
    setView("history");
  }, []);

  const closeHistory = useCallback(() => {
    setView("chat");
  }, []);

  const selectChat = useCallback((entry: ChatHistoryEntry) => {
    setInitialMessages(entry.rawMessages);
    setRestoredChat(entry);
    setSessionKey(`session-${Date.now()}`);
    setView("chat");
  }, []);

  const newChat = useCallback(() => {
    setInitialMessages([]);
    setRestoredChat(null);
    setSessionKey(`session-${Date.now()}`);
    setView("chat");
  }, []);

  return (
    <ModelProvider>
      <div style={{ width: "100vw", height: "100vh", overflow: "hidden" }}>
        {view === "chat" ? (
          <ChatSession
            key={sessionKey}
            sessionKey={sessionKey}
            initialMessages={initialMessages}
            restoredChat={restoredChat}
            onRestoredChatConsumed={() => setRestoredChat(null)}
            onOpenHistory={openHistory}
            onNewChat={newChat}
          />
        ) : (
          <ChatHistory onClose={closeHistory} onSelectChat={selectChat} />
        )}
      </div>
    </ModelProvider>
  );
};
