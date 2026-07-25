"use client";

import * as React from "react";
import type { AssistantRuntime, Tool } from "@assistant-ui/react";

import { useModelStore, getModelEffortOptions } from "@/lib/model-store";
import { useChatSessionStore } from "@/lib/chat-session-store";
import { useSubagentStore, type SubagentView } from "@/lib/subagents/store";
import {
  NO_FINAL_RESULT_NOTICE,
  resultText,
  transcriptToText,
} from "@/lib/subagents/transcript";
import {
  MAX_SUBAGENT_DEPTH,
  isTerminalStatus,
  type SubagentSpawnInput,
} from "@/lib/subagents/types";

export const LIST_SUBAGENT_OPTIONS_TOOL = "list_subagent_options";
export const SPAWN_SUBAGENT_TOOL = "spawn_subagent";
export const CHECK_IN_SUBAGENT_TOOL = "check_in_subagent";
export const KILL_SUBAGENT_TOOL = "kill_subagent";
export const INJECT_SUBAGENT_CONTEXT_TOOL = "inject_subagent_context";

const REASONING_LEVELS = [
  "off",
  "minimal",
  "low",
  "medium",
  "high",
  "xhigh",
  "max",
] as const;

export type SubagentToolScope = {
  depth: number;
  parentSubagentId: string | null;
};

function generateId(): string {
  if (
    typeof crypto !== "undefined" &&
    typeof crypto.randomUUID === "function"
  ) {
    return crypto.randomUUID();
  }
  return `sub_${Date.now().toString(36)}_${Math.random()
    .toString(36)
    .slice(2, 10)}`;
}

function listOptionsTool(scope: SubagentToolScope): Tool {
  return {
    type: "frontend",
    description:
      "list available subagent model ids reasoning levels and current nesting depth",
    parameters: {
      type: "object",
      additionalProperties: false,
      properties: {},
    },
    execute: async () => {
      const state = useModelStore.getState();
      const models = state.models.map((model) => ({
        id: model.id,
        friendlyName: model.friendlyName ?? model.id,
        supportsReasoning: model.supportsReasoning === true,
        reasoningLevels: getModelEffortOptions(model),
      }));
      return {
        models,
        reasoningLevels: [...REASONING_LEVELS],
        currentDepth: scope.depth,
        maxDepth: MAX_SUBAGENT_DEPTH,
        canSpawn: scope.depth < MAX_SUBAGENT_DEPTH,
      };
    },
  } as Tool;
}

function spawnTool(scope: SubagentToolScope): Tool {
  return {
    type: "frontend",
    description:
      "spawn an asynchronous subagent with its own prompt model and reasoning level",
    parameters: {
      type: "object",
      additionalProperties: false,
      required: ["label", "system_prompt", "user_prompt", "model_id"],
      properties: {
        label: {
          type: "string",
          minLength: 1,
          maxLength: 80,
          description:
            "A short 2 to 5 word Title Case name for the subagent describing its task, e.g. 'Sketch Constraint Audit'.",
        },
        system_prompt: {
          type: "string",
          minLength: 1,
          description:
            "The subagent's system prompt. Define its role, constraints, and how it should report back.",
        },
        user_prompt: {
          type: "string",
          minLength: 1,
          description:
            "The concrete task for the subagent to start on right now.",
        },
        model_id: {
          type: "string",
          minLength: 1,
          description:
            "The model id to run the subagent on. Call list_subagent_options to see valid ids.",
        },
        reasoning_effort: {
          type: "string",
          enum: [...REASONING_LEVELS],
          description:
            "Reasoning level for the subagent. Use 'off' to disable reasoning, or minimal/low/medium/high/xhigh/max. Defaults to medium. Ignored if the model does not support reasoning.",
        },
      },
    },
    execute: async (rawArgs: Record<string, unknown>) => {
      const label = String(rawArgs?.label ?? "").trim();
      const systemPrompt = String(rawArgs?.system_prompt ?? "").trim();
      const userPrompt = String(rawArgs?.user_prompt ?? "").trim();
      const modelId = String(rawArgs?.model_id ?? "").trim();
      const reasoningEffortRaw = String(
        rawArgs?.reasoning_effort ?? "medium",
      ).trim();
      const reasoningEffort = (REASONING_LEVELS as readonly string[]).includes(
        reasoningEffortRaw,
      )
        ? (reasoningEffortRaw as SubagentSpawnInput["reasoningEffort"])
        : "medium";

      if (!label || !systemPrompt || !userPrompt || !modelId) {
        return {
          success: false,
          error:
            "label, system_prompt, user_prompt, and model_id are all required.",
        };
      }

      const modelState = useModelStore.getState();
      if (!modelState.models.some((model) => model.id === modelId)) {
        return {
          success: false,
          error: `Unknown model_id "${modelId}". Call list_subagent_options for valid ids.`,
        };
      }

      if (scope.depth >= MAX_SUBAGENT_DEPTH) {
        return {
          success: false,
          error: `Cannot spawn: subagents may not nest deeper than depth ${MAX_SUBAGENT_DEPTH}.`,
        };
      }

      const chatId = useChatSessionStore.getState().ensureActiveSession();
      const input: SubagentSpawnInput = {
        id: generateId(),
        chatId,
        parentSubagentId: scope.parentSubagentId,
        depth: scope.depth + 1,
        label,
        systemPrompt,
        userPrompt,
        modelId,
        reasoningEffort,
      };

      try {
        const record = await useSubagentStore.getState().spawn(input);
        return {
          success: true,
          subagent_id: record.id,
          label: record.label,
          model_id: record.modelId,
          reasoning_effort: record.reasoningEffort,
          status: record.status,
          note: "The subagent is starting in the background. Use check_in_subagent to read its progress.",
        };
      } catch (err) {
        return {
          success: false,
          error: err instanceof Error ? err.message : String(err),
        };
      }
    },
  } as Tool;
}

function subagentThoughtsText(subagentId: string): string {
  const view = useSubagentStore.getState().get(subagentId);
  if (!view) return "";
  return transcriptToText(view.transcript);
}

function finalResultFor(view: SubagentView): string | null {
  const summary = view.summary?.trim();
  if (summary && summary.length > 0) return summary;
  if (!isTerminalStatus(view.status)) return null;
  if (view.status === "failed") {
    const error = view.error?.trim();
    return error && error.length > 0
      ? `This subagent failed before producing a deliverable: ${error}`
      : "This subagent failed before producing a deliverable.";
  }
  if (view.status === "killed") {
    return "This subagent was stopped before producing a deliverable.";
  }
  const derived = resultText(view.transcript).trim();
  return derived.length > 0 ? derived : NO_FINAL_RESULT_NOTICE;
}

function checkInTool(scope: SubagentToolScope): Tool {
  return {
    type: "frontend",
    description: "read a subagent status final result and chain of thought",
    parameters: {
      type: "object",
      additionalProperties: false,
      properties: {
        subagent_id: {
          type: "string",
          description:
            "The id returned by spawn_subagent. Omit to summarize all of your subagents.",
        },
      },
    },
    execute: async (rawArgs: Record<string, unknown>) => {
      const store = useSubagentStore.getState();
      const targetId =
        typeof rawArgs?.subagent_id === "string" &&
        rawArgs.subagent_id.trim().length > 0
          ? rawArgs.subagent_id.trim()
          : null;

      const isMine = (parentSubagentId: string | null) =>
        parentSubagentId === scope.parentSubagentId;

      if (targetId) {
        const view = store.get(targetId);
        if (!view || !isMine(view.parentSubagentId)) {
          return {
            success: false,
            error: `No subagent with id "${targetId}" spawned by you.`,
          };
        }
        return {
          success: true,
          subagent_id: view.id,
          label: view.label,
          status: view.status,
          is_finished: isTerminalStatus(view.status),
          is_streaming: view.isStreaming,
          model_id: view.modelId,
          final_result: finalResultFor(view),
          summary: view.summary,
          error: view.error,
          chain_of_thought: subagentThoughtsText(view.id),
        };
      }

      const chatId = useChatSessionStore.getState().ensureActiveSession();
      const mine = store
        .listForChat(chatId)
        .filter((view) => isMine(view.parentSubagentId));
      return {
        success: true,
        subagents: mine.map((view) => ({
          subagent_id: view.id,
          label: view.label,
          status: view.status,
          is_finished: isTerminalStatus(view.status),
          is_streaming: view.isStreaming,
          final_result: finalResultFor(view),
          error: view.error,
          latest: view.latestText.slice(0, 400),
        })),
      };
    },
  } as Tool;
}

function killTool(scope: SubagentToolScope): Tool {
  return {
    type: "frontend",
    description: "stop a running subagent and its nested subagents",
    parameters: {
      type: "object",
      additionalProperties: false,
      required: ["subagent_id"],
      properties: {
        subagent_id: {
          type: "string",
          minLength: 1,
          description: "The id of the subagent to stop.",
        },
      },
    },
    execute: async (rawArgs: Record<string, unknown>) => {
      const store = useSubagentStore.getState();
      const targetId = String(rawArgs?.subagent_id ?? "").trim();
      const view = store.get(targetId);
      if (!view || view.parentSubagentId !== scope.parentSubagentId) {
        return {
          success: false,
          error: `No subagent with id "${targetId}" spawned by you.`,
        };
      }
      if (isTerminalStatus(view.status)) {
        return {
          success: true,
          subagent_id: targetId,
          status: view.status,
          note: "The subagent had already finished.",
        };
      }
      await store.kill(targetId);
      return { success: true, subagent_id: targetId, status: "killed" };
    },
  } as Tool;
}

function injectTool(scope: SubagentToolScope): Tool {
  return {
    type: "frontend",
    description:
      "inject context or a course correction into a running subagent",
    parameters: {
      type: "object",
      additionalProperties: false,
      required: ["subagent_id", "content"],
      properties: {
        subagent_id: {
          type: "string",
          minLength: 1,
          description: "The id of the subagent to steer.",
        },
        content: {
          type: "string",
          minLength: 1,
          description: "The context, correction, or extra instruction to send.",
        },
      },
    },
    execute: async (rawArgs: Record<string, unknown>) => {
      const store = useSubagentStore.getState();
      const targetId = String(rawArgs?.subagent_id ?? "").trim();
      const content = String(rawArgs?.content ?? "").trim();
      const view = store.get(targetId);
      if (!view || view.parentSubagentId !== scope.parentSubagentId) {
        return {
          success: false,
          error: `No subagent with id "${targetId}" spawned by you.`,
        };
      }
      if (isTerminalStatus(view.status)) {
        return {
          success: false,
          error: "The subagent has already finished; nothing to inject into.",
        };
      }
      if (!content) {
        return { success: false, error: "content is required." };
      }
      try {
        await store.inject(targetId, content);
        return {
          success: true,
          subagent_id: targetId,
          note: "Context delivered; the subagent will pick it up on its next step.",
        };
      } catch (err) {
        return {
          success: false,
          error: err instanceof Error ? err.message : String(err),
        };
      }
    },
  } as Tool;
}

export function useSubagentTools(
  runtime: AssistantRuntime,
  scope: SubagentToolScope,
): void {
  const depth = scope.depth;
  const parentSubagentId = scope.parentSubagentId;

  React.useEffect(() => {
    const localScope: SubagentToolScope = { depth, parentSubagentId };

    const tools: Record<string, Tool> = {
      [LIST_SUBAGENT_OPTIONS_TOOL]: listOptionsTool(localScope),
      [CHECK_IN_SUBAGENT_TOOL]: checkInTool(localScope),
      [KILL_SUBAGENT_TOOL]: killTool(localScope),
      [INJECT_SUBAGENT_CONTEXT_TOOL]: injectTool(localScope),
    };
    if (depth < MAX_SUBAGENT_DEPTH) {
      tools[SPAWN_SUBAGENT_TOOL] = spawnTool(localScope);
    }

    const unregister = runtime.registerModelContextProvider({
      getModelContext: () => ({ tools }),
    });

    return () => {
      unregister();
    };
  }, [runtime, depth, parentSubagentId]);
}
