"use client";

import * as React from "react";
import {
  AssistantChatTransport,
  useChatRuntime,
} from "@assistant-ui/react-ai-sdk";
import { lastAssistantMessageIsCompleteWithToolCalls } from "ai";
import type { ThreadMessage } from "@assistant-ui/react";

import { useAuthStore } from "@/lib/auth/auth-store";
import { FileUploadAttachmentAdapter } from "@/lib/attachment-adapter";
import { apiGetSubagentTranscript } from "@/lib/subagents/api";
import { useSharedMcpTools } from "@/lib/subagents/use-shared-mcp-tools";
import { useSubagentTools } from "@/lib/subagents/tools";
import {
  TOP_LEVEL_TOOLTIP_KEY,
  sanitizeTopLevelTooltip,
} from "@/lib/mcp/tools";
import {
  useSubagentStore,
  type SubagentTranscriptEntry,
  type SubagentThoughtPart,
} from "@/lib/subagents/store";
import type { SubagentView } from "@/lib/subagents/store";
import { fallbackResultText } from "@/lib/subagents/transcript";

const SUMMARY_MAX_LENGTH = 2000;

const FINALIZE_REQUEST =
  "Your run ended without a final answer. Reply now, in this single message, with the complete deliverable that was requested. Write it as plain text and do not call any tools.";

type PartRecord = {
  type?: string;
  text?: string;
  toolName?: string;
  args?: Record<string, unknown>;
};

function toThoughtPart(part: PartRecord): SubagentThoughtPart | null {
  if (part.type === "text" && typeof part.text === "string") {
    return { kind: "text", text: part.text };
  }
  if (part.type === "reasoning" && typeof part.text === "string") {
    return { kind: "reasoning", text: part.text };
  }
  if (part.type === "tool-call" && typeof part.toolName === "string") {
    const tooltip = sanitizeTopLevelTooltip(part.args?.[TOP_LEVEL_TOOLTIP_KEY]);
    return { kind: "tool", toolName: part.toolName, tooltip };
  }
  return null;
}

function toTranscript(
  messages: readonly ThreadMessage[],
): SubagentTranscriptEntry[] {
  const entries: SubagentTranscriptEntry[] = [];
  for (const message of messages) {
    const role = message.role;
    if (role !== "assistant" && role !== "user" && role !== "system") continue;
    const content = Array.isArray(message.content) ? message.content : [];
    const parts: SubagentThoughtPart[] = [];
    for (const raw of content) {
      const converted = toThoughtPart(raw as PartRecord);
      if (converted) parts.push(converted);
    }
    if (parts.length > 0) {
      entries.push({ role, parts });
    }
  }
  return entries;
}

function InnerRunner({ subagent }: { subagent: SubagentView }) {
  const subagentId = subagent.id;
  const depth = subagent.depth;

  const transport = React.useMemo(
    () =>
      new AssistantChatTransport({
        api: "/api/subagents/completions",
        prepareSendMessagesRequest: ({ messages, body }) => {
          const token = useAuthStore.getState().getAccessToken();
          const headers: Record<string, string> = {};
          if (token) {
            headers.Authorization = `Bearer ${token}`;
          }
          const last = messages[messages.length - 1];
          const parentId =
            messages.length >= 2 ? messages[messages.length - 2].id : null;
          return {
            headers,
            body: { ...body, subagentId, message: last, parentId },
          };
        },
      }),
    [subagentId],
  );

  const handleError = React.useCallback(
    (error: Error) => {
      useSubagentStore.getState().setError(subagentId, error.message);
    },
    [subagentId],
  );

  const runtime = useChatRuntime({
    transport,
    onError: handleError,
    sendAutomaticallyWhen: lastAssistantMessageIsCompleteWithToolCalls,
    adapters: {
      attachments: new FileUploadAttachmentAdapter(),
    },
    ...({ experimental_throttle: 50 } as { experimental_throttle: number }),
  });

  useSharedMcpTools(runtime);
  useSubagentTools(runtime, {
    depth,
    parentSubagentId: subagentId,
  });

  const startedRef = React.useRef(false);
  const finishedRef = React.useRef(false);
  const finalizeRequestedRef = React.useRef(false);
  const mountedRef = React.useRef(true);

  React.useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
    };
  }, []);

  React.useEffect(() => {
    const store = useSubagentStore.getState();
    store.registerRuntime(subagentId, {
      runtime,
      cancel: () => {
        try {
          runtime.thread.cancelRun();
        } catch {}
      },
    });
    return () => {
      useSubagentStore.getState().unregisterRuntime(subagentId);
    };
  }, [runtime, subagentId]);

  React.useEffect(() => {
    if (startedRef.current) return;
    startedRef.current = true;

    let cancelled = false;
    const start = async () => {
      const store = useSubagentStore.getState();
      let resumed: SubagentTranscriptEntry[] | null = null;
      try {
        const existing = await apiGetSubagentTranscript(subagentId);
        if (existing && existing.exported.messages.length > 0) {
          runtime.thread.import(existing.exported);
          resumed = toTranscript(runtime.thread.getState().messages);
        }
      } catch {
        resumed = null;
      }
      if (cancelled) return;

      if (resumed && resumed.some((entry) => entry.role === "assistant")) {
        finishedRef.current = true;
        store.updateTranscript(subagentId, resumed, false);
        store.setError(
          subagentId,
          "This subagent's live run was interrupted (the page reloaded). Its earlier transcript is preserved.",
        );
        return;
      }

      store.setStatus(subagentId, "running");
      runtime.thread.append({
        role: "user",
        content: [{ type: "text", text: subagent.userPrompt }],
      });
    };

    void start();
    return () => {
      cancelled = true;
    };
  }, [runtime, subagentId, subagent.userPrompt]);

  React.useEffect(() => {
    const sync = () => {
      const state = runtime.thread.getState();
      const store = useSubagentStore.getState();
      const view = store.get(subagentId);
      if (!view) return;
      if (view.status === "killed") return;

      const transcript = toTranscript(state.messages);
      store.updateTranscript(subagentId, transcript, state.isRunning);

      if (!state.isRunning && startedRef.current && !finishedRef.current) {
        const hasAssistant = state.messages.some(
          (message) => message.role === "assistant",
        );
        if (hasAssistant) {
          const current = store.get(subagentId);
          if (current && current.status === "running") {
            const latest = current.latestText.trim();
            if (latest.length === 0 && !finalizeRequestedRef.current) {
              finalizeRequestedRef.current = true;
              queueMicrotask(() => {
                if (!mountedRef.current) return;
                const live = useSubagentStore.getState().get(subagentId);
                if (!live || live.status !== "running") return;
                runtime.thread.append({
                  role: "user",
                  content: [{ type: "text", text: FINALIZE_REQUEST }],
                });
              });
              return;
            }
            finishedRef.current = true;
            const result =
              latest.length > 0 ? latest : fallbackResultText(transcript);
            store.setStatus(subagentId, "completed");
            store.setSummary(subagentId, result.slice(0, SUMMARY_MAX_LENGTH));
          } else {
            finishedRef.current = true;
          }
        }
      }
    };

    sync();
    const unsubscribe = runtime.thread.subscribe(sync);
    return () => {
      unsubscribe();
    };
  }, [runtime, subagentId]);

  return null;
}

export function SubagentRunner({ subagentId }: { subagentId: string }) {
  const subagent = useSubagentStore((s) => s.subagents[subagentId]);
  if (!subagent) return null;
  return <InnerRunner subagent={subagent} />;
}
