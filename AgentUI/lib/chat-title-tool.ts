"use client"

import * as React from "react"
import type { AssistantRuntime, Tool } from "@assistant-ui/react"

import { useChatSessionStore } from "./chat-session-store"
import { resolvePhosphorIcon } from "./phosphor-icon"

export const SET_CHAT_NAME_TOOL = "set_chat_name"

const MIN_WORDS = 2
const MAX_WORDS = 5

type SetChatNameArgs = {
  name?: unknown
  icon?: unknown
}

type SetChatNameResult =
  | { success: true; name: string; icon: string }
  | { success: false; error: string }

function countWords(value: string): number {
  const trimmed = value.trim()
  if (trimmed.length === 0) return 0
  return trimmed.split(/\s+/).length
}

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
}

function createSetChatNameTool(): Tool {
  return {
    type: "frontend",
    description:
      "Set the title and icon for the current chat. Call this exactly once, immediately after the user's first message, to summarize the conversation. The name MUST be 2-5 words. The icon MUST be a valid Phosphor icon name. This can only be set one time per chat.",
    parameters,
    execute: async (rawArgs: SetChatNameArgs): Promise<SetChatNameResult> => {
      const store = useChatSessionStore.getState()

      if (store.activeId !== null) {
        return {
          success: false,
          error:
            "The chat name has already been set and cannot be changed again.",
        }
      }

      const name = typeof rawArgs?.name === "string" ? rawArgs.name.trim() : ""
      const icon = typeof rawArgs?.icon === "string" ? rawArgs.icon.trim() : ""

      if (name.length === 0) {
        return { success: false, error: "The 'name' field is required." }
      }
      if (icon.length === 0) {
        return { success: false, error: "The 'icon' field is required." }
      }

      const words = countWords(name)
      if (words < MIN_WORDS || words > MAX_WORDS) {
        return {
          success: false,
          error: `The name must be between ${MIN_WORDS} and ${MAX_WORDS} words. You provided ${words} word(s): "${name}". Choose a shorter or longer title.`,
        }
      }

      if (resolvePhosphorIcon(icon) === null) {
        return {
          success: false,
          error: `"${icon}" is not a valid Phosphor icon name. Provide a real Phosphor icon in PascalCase, such as "Rocket", "ChatCircle", or "Code".`,
        }
      }

      store.createSession({ name, icon })

      return { success: true, name, icon }
    },
  } as Tool
}

export function useChatTitleTool(runtime: AssistantRuntime): void {
  React.useEffect(() => {
    const tool = createSetChatNameTool()
    const unregister = runtime.registerModelContextProvider({
      getModelContext: () => ({
        tools: { [SET_CHAT_NAME_TOOL]: tool },
      }),
    })

    return () => {
      unregister()
    }
  }, [runtime])
}
