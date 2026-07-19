"use client";

import * as React from "react";
import { AssistantRuntimeProvider } from "@assistant-ui/react";
import { useChatRuntime } from "@assistant-ui/react-ai-sdk";
import { lastAssistantMessageIsCompleteWithToolCalls } from "ai";

import { FileUploadAttachmentAdapter } from "@/lib/attachment-adapter";
import { useModelStore } from "@/lib/model-store";
import { useAuthStore } from "@/lib/auth/auth-store";
import { useChatSessionStore } from "@/lib/chat-session-store";
import { useMcp } from "@/lib/mcp/use-mcp";
import { useSelectionContext } from "@/lib/use-selection-context";
import { useChatTitleTool } from "@/lib/chat-title-tool";
import { useFollowUpTool } from "@/lib/follow-up-tool";
import { useWaitTool } from "@/lib/wait-tool";
import { useSubagentTools } from "@/lib/subagents/tools";
import { useChatSessionHydration } from "@/lib/chat-session-sync";
import { useErrorToastStore } from "@/lib/error-toast-store";
import { apiUpdateMessageTiming } from "@/lib/chat-api";
import { resumableStorage } from "@/lib/resumable-client";
import { TimedAssistantChatTransport } from "@/lib/timed-assistant-chat-transport";
import { SubagentManager } from "@/components/subagents/subagent-manager";

const PARENT_SUBAGENT_SCOPE = { depth: 0, parentSubagentId: null } as const;

export function RuntimeProvider({ children }: { children: React.ReactNode }) {
  const selectedModelRef = React.useRef<string | null>(
    useModelStore.getState().selectedModel,
  );
  const reasoningRef = React.useRef<boolean>(false);
  const reasoningEffortRef = React.useRef<string>("medium");

  const computeReasoning = React.useCallback((modelId: string | null) => {
    if (!modelId) return false;
    const state = useModelStore.getState();
    const model = state.models.find((m) => m.id === modelId);
    if (model?.supportsReasoning !== true) return false;
    return state.getReasoningEffort(modelId) !== "off";
  }, []);

  React.useEffect(() => {
    const sync = (modelId: string | null) => {
      selectedModelRef.current = modelId;
      reasoningRef.current = computeReasoning(modelId);
      reasoningEffortRef.current = useModelStore
        .getState()
        .getReasoningEffort(modelId);
    };
    sync(useModelStore.getState().selectedModel);
    return useModelStore.subscribe((state) => sync(state.selectedModel));
  }, [computeReasoning]);

  const transport = React.useMemo(
    () =>
      new TimedAssistantChatTransport({
        api: "/api/chat",
        onClientTiming: ({ chatId, messageId, timingId, clientTotalMs }) => {
          void apiUpdateMessageTiming({
            chatId,
            messageId,
            timingId,
            clientTotalMs,
          }).catch((error: unknown) => {
            console.warn("[chat] failed to persist client timing", error);
          });
        },
        resumable: {
          storage: resumableStorage,
          resumeApi: (streamId) =>
            `/api/chat/resume/${encodeURIComponent(streamId)}`,
        },
        prepareReconnectToStreamRequest: () => {
          const token = useAuthStore.getState().getAccessToken();
          const headers: Record<string, string> = {};
          if (token) {
            headers.Authorization = `Bearer ${token}`;
          }
          return { headers };
        },
        prepareSendMessagesRequest: ({
          id,
          messages,
          trigger,
          messageId,
          requestMetadata,
          body,
        }) => {
          const model = selectedModelRef.current;
          const token = useAuthStore.getState().getAccessToken();
          const chatId = useChatSessionStore.getState().ensureActiveSession();
          const headers: Record<string, string> = {};
          if (token) {
            headers.Authorization = `Bearer ${token}`;
          }
          const common = {
            ...body,
            id,
            chatId,
            trigger,
            messageId,
            metadata: requestMetadata,
            ...(model ? { model } : {}),
            ...(reasoningRef.current
              ? {
                  reasoning: true,
                  reasoningEffort: reasoningEffortRef.current,
                }
              : {}),
          };
          if (trigger === "submit-message" && messages.length > 0) {
            const last = messages[messages.length - 1];
            const parentId =
              messages.length >= 2 ? messages[messages.length - 2].id : null;
            return {
              headers,
              body: { ...common, mode: "append", message: last, parentId },
            };
          }
          return { headers, body: { ...common, mode: "full", messages } };
        },
      }),
    [],
  );

  const handleError = React.useCallback((error: Error) => {
    useErrorToastStore.getState().pushError(error);
  }, []);

  const runtime = useChatRuntime({
    transport,
    onError: handleError,
    sendAutomaticallyWhen: lastAssistantMessageIsCompleteWithToolCalls,
    adapters: {
      attachments: new FileUploadAttachmentAdapter(),
    },
    ...({ experimental_throttle: 50 } as { experimental_throttle: number }),
  });

  useMcp(runtime);
  useSelectionContext(runtime);
  useChatTitleTool(runtime);
  useFollowUpTool(runtime);
  useWaitTool(runtime);
  useSubagentTools(runtime, PARENT_SUBAGENT_SCOPE);
  useChatSessionHydration();

  return (
    <AssistantRuntimeProvider runtime={runtime}>
      <SubagentManager />
      {children}
    </AssistantRuntimeProvider>
  );
}
