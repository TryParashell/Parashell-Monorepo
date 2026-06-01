import { createOpenAI } from "@ai-sdk/openai"
import { streamText, convertToModelMessages, stepCountIs } from "ai"
import type { UIMessage } from "ai"
import { frontendTools } from "@assistant-ui/react-ai-sdk"

export const runtime = "edge"
export const maxDuration = 30

const MODEL = process.env.OPENAI_CHAT_MODEL ?? "gpt-4o-mini"

const openai = createOpenAI({
  apiKey: process.env.OPENAI_API_KEY,
  baseURL: process.env.OPENAI_BASE_URL,
})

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
    reasoningEffort?: "low" | "medium" | "high"
  } = await req.json()

  const effort: "low" | "medium" | "high" =
    reasoningEffort === "low" || reasoningEffort === "high"
      ? reasoningEffort
      : "medium"

  const result = streamText({
    model: openai(model ?? MODEL),
    system,
    messages: await convertToModelMessages(messages),
    tools: {
      ...frontendTools(tools ?? {}),
    },
    stopWhen: stepCountIs(10),
    ...(reasoning
      ? {
          providerOptions: {
            openai: {
              reasoningEffort: effort,
            },
          },
        }
      : {}),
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
