"use client";

import * as React from "react";
import type { AssistantRuntime, Tool } from "@assistant-ui/react";

import { useChatSessionStore } from "./chat-session-store";
import { DEFAULT_ICON_NAME, resolvePhosphorIcon } from "./phosphor-icon";

export const SET_CHAT_NAME_TOOL = "set_chat_name";

const DEFAULT_NAME = "New chat";

type SetChatNameArgs = {
  name?: unknown;
  icon?: unknown;
};

type SetChatNameResult =
  | { success: true; name: string; icon: string }
  | { success: false; error: string };

const parameters: Record<string, unknown> = {
  type: "object",
  additionalProperties: false,
  required: ["name", "icon"],
  properties: {
    name: {
      type: "string",
      minLength: 1,
      description:
        "The chat title. MUST be between 2 and 5 words. No more than 5 words under any circumstances. Title Case, no quotes, no trailing punctuation.",
    },
    icon: {
      type: "string",
      minLength: 1,
      description:
        "A single Phosphor icon name describing the conversation, e.g. 'Rocket', 'ChatCircle', 'Code', 'Brain', 'Lightbulb', 'Globe'. Use PascalCase. Pick any Phosphor icon you know that best represents the topic.",
    },
  },
};

function createSetChatNameTool(): Tool {
  return {
    type: "frontend",
    description:
      'Set the title and icon for the current chat. Call this exactly once, immediately after the user\'s first message, to summarize the conversation. Aim for a 2-5 word Title Case name and a valid Phosphor icon name in PascalCase. If the name is empty it defaults to "New chat"; if the icon is missing or not a real Phosphor icon it defaults to "Chat". This can only be set one time per chat.',
    parameters,
    execute: async (rawArgs: SetChatNameArgs): Promise<SetChatNameResult> => {
      const store = useChatSessionStore.getState();

      const rawName =
        typeof rawArgs?.name === "string" ? rawArgs.name.trim() : "";
      const rawIcon =
        typeof rawArgs?.icon === "string" ? rawArgs.icon.trim() : "";

      const name = rawName.length > 0 ? rawName : DEFAULT_NAME;
      const icon =
        rawIcon.length > 0 && resolvePhosphorIcon(rawIcon) !== null
          ? rawIcon
          : DEFAULT_ICON_NAME;

      const id = store.ensureActiveSession();
      const applied = store.setSessionTitle(id, name, icon);

      if (!applied) {
        return {
          success: false,
          error:
            "The chat name has already been set and cannot be changed again.",
        };
      }

      return { success: true, name, icon };
    },
  } as Tool;
}

export function useChatTitleTool(runtime: AssistantRuntime): void {
  React.useEffect(() => {
    const tool = createSetChatNameTool();
    const unregister = runtime.registerModelContextProvider({
      getModelContext: () => ({
        tools: { [SET_CHAT_NAME_TOOL]: tool },
      }),
    });

    return () => {
      unregister();
    };
  }, [runtime]);
}
