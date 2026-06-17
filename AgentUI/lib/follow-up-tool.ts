"use client";

import * as React from "react";
import type { AssistantRuntime, Tool } from "@assistant-ui/react";

export const SUGGEST_FOLLOW_UPS_TOOL = "suggest_follow_ups";

const MIN_SUGGESTIONS = 2;
const MAX_SUGGESTIONS = 3;
const MAX_LENGTH = 120;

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
      minItems: MIN_SUGGESTIONS,
      maxItems: MAX_SUGGESTIONS,
      items: {
        type: "string",
        minLength: 1,
        maxLength: MAX_LENGTH,
      },
      description:
        "Between 2 and 3 short, natural follow-up questions the user is likely to ask next, phrased from the user's point of view. Each should be a single concise sentence under 120 characters, end with a question mark, and avoid duplicating each other.",
    },
  },
};

export function parseFollowUpSuggestions(value: unknown): string[] {
  if (!Array.isArray(value)) return [];
  const seen = new Set<string>();
  const result: string[] = [];
  for (const entry of value) {
    if (typeof entry !== "string") continue;
    const trimmed = entry.trim();
    if (trimmed.length === 0) continue;
    const key = trimmed.toLowerCase();
    if (seen.has(key)) continue;
    seen.add(key);
    result.push(trimmed.slice(0, MAX_LENGTH));
    if (result.length >= MAX_SUGGESTIONS) break;
  }
  return result;
}

function createSuggestFollowUpsTool(): Tool {
  return {
    type: "frontend",
    description:
      "Propose 2-3 follow-up questions the user might want to ask next. Call this once at the very end of your reply, after you have finished answering. The questions are shown to the user as one-click suggestions; they are never displayed as a tool call. Do not mention this tool to the user.",
    parameters,
    execute: async (
      rawArgs: SuggestFollowUpsArgs,
    ): Promise<SuggestFollowUpsResult> => {
      const suggestions = parseFollowUpSuggestions(rawArgs?.suggestions);

      if (suggestions.length < MIN_SUGGESTIONS) {
        return {
          success: false,
          error: `Provide between ${MIN_SUGGESTIONS} and ${MAX_SUGGESTIONS} distinct, non-empty follow-up questions. After deduplicating and trimming, only ${suggestions.length} valid suggestion(s) remained.`,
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
