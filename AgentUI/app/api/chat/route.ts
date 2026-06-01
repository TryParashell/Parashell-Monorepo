import { createOpenAI } from "@ai-sdk/openai"
import {
  streamText,
  convertToModelMessages,
  stepCountIs,
  wrapLanguageModel,
  extractReasoningMiddleware,
} from "ai"
import type { UIMessage } from "ai"
import { frontendTools } from "@assistant-ui/react-ai-sdk"

import { createReasoningFetch, type ReasoningEffort } from "@/lib/openrouter-reasoning"

export const runtime = "edge"
export const maxDuration = 30

const MODEL = process.env.OPENAI_CHAT_MODEL ?? "gpt-4o-mini"

export async function POST(req: Request) {
  if (!process.env.OPENAI_API_KEY) {
    return new Response(
      JSON.stringify({
        error:
          "OPENAI_API_KEY is not set. Add it to your environment to enable chat responses.",
      }),
      { status: 500, headers: { "content-type": "application/json" } }
    )
  }

  const {
    messages,
    system,
    tools,
    model,
    reasoning,
    reasoningEffort,
  }: {
    messages: UIMessage[]
    system?: string
    tools?: Parameters<typeof frontendTools>[0]
    model?: string
    reasoning?: boolean
    reasoningEffort?: ReasoningEffort
  } = await req.json()

  const VALID_EFFORTS: ReasoningEffort[] = [
    "minimal",
    "low",
    "medium",
    "high",
    "xhigh",
  ]
  const effort: ReasoningEffort =
    reasoningEffort && VALID_EFFORTS.includes(reasoningEffort)
      ? reasoningEffort
      : "medium"

  const reasoningEnabled = reasoning === true

  const openai = createOpenAI({
    apiKey: process.env.OPENAI_API_KEY,
    baseURL: process.env.OPENAI_BASE_URL,
    fetch: createReasoningFetch(reasoningEnabled, effort),
  })

  const baseModel = openai.chat(model ?? MODEL)

  const languageModel = reasoningEnabled
    ? wrapLanguageModel({
        model: baseModel,
        middleware: extractReasoningMiddleware({ tagName: "think" }),
      })
    : baseModel

  const result = streamText({
    model: languageModel,
    system,
    messages: await convertToModelMessages(messages),
    tools: {
      ...frontendTools(tools ?? {}),
    },
    stopWhen: stepCountIs(10),
  })

  return result.toUIMessageStreamResponse({
    sendReasoning: true,
    messageMetadata: ({ part }) => {
      if (part.type === "finish") {
        return { usage: part.totalUsage }
      }
      if (part.type === "finish-step") {
        return { modelId: part.response.modelId }
      }
      return undefined
    },
  })
}
