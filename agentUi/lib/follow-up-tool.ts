"use client";

import * as React from "react";
import type { AssistantRuntime, Tool } from "@assistant-ui/react";

export const SUGGEST_FOLLOW_UPS_TOOL = "suggest_follow_ups";

const MAX_SUGGESTIONS = 3;
const MIN_WORDS = 1;
const MAX_WORDS = 10;
const MAX_LENGTH = 80;

type SuggestFollowUpsArgs = {
  suggestions?: unknown;
};

type SuggestFollowUpsResult =
  | { success: true; suggestions: string[] }
  | { success: false; error: string };

const parameters: Record<string, unknown> = {
  type: "object",
  additionalProperties: false,
  required: ["suggestions"],
  properties: {
    suggestions: {
      type: "array",
      minItems: 1,
      maxItems: MAX_SUGGESTIONS,
      items: {
        type: "string",
        minLength: 1,
        maxLength: MAX_LENGTH,
        description:
          "A short follow-up question phrased from the user's point of view, between 1 and 10 words.",
      },
      description:
        "Up to 3 short, distinct follow-up questions the user is likely to ask next, phrased from the user's point of view. Each must be 1 to 10 words. Only include genuinely useful next steps; omit the call entirely when there are none.",
    },
  },
};

function countWords(value: string): number {
  const trimmed = value.trim();
  if (trimmed.length === 0) return 0;
  return trimmed.split(/\s+/).length;
}

export function parseFollowUpSuggestions(value: unknown): string[] {
  if (!Array.isArray(value)) return [];
  const seen = new Set<string>();
  const result: string[] = [];
  for (const entry of value) {
    if (typeof entry !== "string") continue;
    const trimmed = entry.trim();
    const words = countWords(trimmed);
    if (words < MIN_WORDS || words > MAX_WORDS) continue;
    const key = trimmed.toLowerCase();
    if (seen.has(key)) continue;
    seen.add(key);
    result.push(trimmed);
    if (result.length >= MAX_SUGGESTIONS) break;
  }
  return result;
}

function createSuggestFollowUpsTool(): Tool {
  return {
    type: "frontend",
    description:
      "Propose up to 3 short follow-up questions the user might want to ask next. Calling this is optional: only call it when there are genuinely useful follow-ups, and call it once at the very end of your reply. Each question must be 1 to 10 words, phrased from the user's point of view. The questions are shown to the user as one-click suggestions; they are never displayed as a tool call. Do not mention this tool to the user.",
    parameters,
    execute: async (
      rawArgs: SuggestFollowUpsArgs,
    ): Promise<SuggestFollowUpsResult> => {
      const suggestions = parseFollowUpSuggestions(rawArgs?.suggestions);

      if (suggestions.length === 0) {
        return {
          success: false,
          error: `Provide 1 to ${MAX_SUGGESTIONS} follow-up questions, each between ${MIN_WORDS} and ${MAX_WORDS} words. None of the provided suggestions met those requirements. If there are no useful follow-ups, do not call this tool at all.`,
        };
      }

      return { success: true, suggestions };
    },
  } as Tool;
}

export function useFollowUpTool(runtime: AssistantRuntime): void {
  React.useEffect(() => {
    const tool = createSuggestFollowUpsTool();
    const unregister = runtime.registerModelContextProvider({
      getModelContext: () => ({
        tools: { [SUGGEST_FOLLOW_UPS_TOOL]: tool },
      }),
    });

    return () => {
      unregister();
    };
  }, [runtime]);
}
