import { openai } from "@ai-sdk/openai"
import { streamText, convertToModelMessages, stepCountIs } from "ai"
import type { UIMessage } from "ai"
import { frontendTools } from "@assistant-ui/react-ai-sdk"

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
  }: {
    messages: UIMessage[]
    system?: string
    tools?: Parameters<typeof frontendTools>[0]
  } = await req.json()

  const result = streamText({
    model: openai(MODEL),
    system,
    messages: await convertToModelMessages(messages),
    tools: {
      ...frontendTools(tools ?? {}),
    },
    stopWhen: stepCountIs(10),
  })

  return result.toUIMessageStreamResponse({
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
