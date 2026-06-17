import { createOpenAI } from "@ai-sdk/openai";
import {
  streamText,
  convertToModelMessages,
  stepCountIs,
  wrapLanguageModel,
  extractReasoningMiddleware,
} from "ai";
import type { UIMessage } from "ai";
import { frontendTools } from "@assistant-ui/react-ai-sdk";

import {
  createReasoningFetch,
  type ReasoningEffort,
} from "@/lib/openrouter-reasoning";
import { applyImageContextWindow, isOpenAiModel } from "@/lib/image-context";
import { offloadImagesInMessages } from "@/lib/ephemeral-offload";
import { extractReadableError } from "@/lib/error-message";

export const runtime = "edge";
export const maxDuration = 30;

const MODEL = process.env.OPENAI_CHAT_MODEL ?? "NA";

const CHAT_TITLE_INSTRUCTION = `You have a tool named "set_chat_name". On the very first assistant turn of a new conversation, before or alongside your reply to the user's first message, you MUST call "set_chat_name" exactly once to title the chat. The "name" argument MUST be between 2 and 5 words (never more than 5), in Title Case, with no surrounding quotes or trailing punctuation. The "icon" argument MUST be a valid Phosphor icon name in PascalCase (for example "Rocket", "ChatCircle", "Code", "Brain", "Lightbulb"). Choose an icon that best represents the conversation topic. You may only set the chat name once per conversation; do not call this tool again after it has succeeded. Do not mention this tool or the chat title to the user.`;

function composeSystem(system?: string): string {
  if (system && system.trim().length > 0) {
    return `${system.trim()}\n\n${CHAT_TITLE_INSTRUCTION}`;
  }
  return CHAT_TITLE_INSTRUCTION;
}

export async function POST(req: Request) {
  if (!process.env.OPENAI_API_KEY) {
    return new Response(
      JSON.stringify({
        error:
          "OPENAI_API_KEY is not set. Add it to your environment to enable chat responses.",
      }),
      { status: 500, headers: { "content-type": "application/json" } },
    );
  }

  const {
    messages,
    system,
    tools,
    model,
    reasoning,
    reasoningEffort,
  }: {
    messages: UIMessage[];
    system?: string;
    tools?: Parameters<typeof frontendTools>[0];
    model?: string;
    reasoning?: boolean;
    reasoningEffort?: ReasoningEffort;
  } = await req.json();

  const VALID_EFFORTS: ReasoningEffort[] = [
    "minimal",
    "low",
    "medium",
    "high",
    "xhigh",
  ];
  const effort: ReasoningEffort =
    reasoningEffort && VALID_EFFORTS.includes(reasoningEffort)
      ? reasoningEffort
      : "medium";

  const reasoningEnabled = reasoning === true;

  const openai = createOpenAI({
    apiKey: process.env.OPENAI_API_KEY,
    baseURL: process.env.OPENAI_BASE_URL,
    fetch: createReasoningFetch(reasoningEnabled, effort),
  });

  const baseModel = openai.chat(model ?? MODEL);

  const languageModel = reasoningEnabled
    ? wrapLanguageModel({
        model: baseModel,
        middleware: extractReasoningMiddleware({ tagName: "think" }),
      })
    : baseModel;

  const modelMessages = await offloadImagesInMessages(
    applyImageContextWindow(await convertToModelMessages(messages), {
      openAiDetail: isOpenAiModel(model ?? MODEL),
    }),
  );

  const startTime = Date.now();
  let ttftMs: number | undefined;
  let responseModelId: string | undefined;

  const result = streamText({
    model: languageModel,
    system: composeSystem(system),
    messages: modelMessages,
    tools: {
      ...frontendTools(tools ?? {}),
    },
    stopWhen: stepCountIs(10),
    onChunk: ({ chunk }) => {
      if (
        ttftMs === undefined &&
        (chunk.type === "text-delta" || chunk.type === "reasoning-delta")
      ) {
        ttftMs = Date.now() - startTime;
      }
    },
  });

  return result.toUIMessageStreamResponse({
    sendReasoning: true,
    onError: extractReadableError,
    messageMetadata: ({ part }) => {
      if (part.type === "finish-step") {
        responseModelId = part.response.modelId;
        return undefined;
      }
      if (part.type === "finish") {
        return {
          custom: {
            usage: part.totalUsage,
            totalMs: Date.now() - startTime,
            ...(ttftMs !== undefined ? { ttftMs } : {}),
            ...(responseModelId ? { modelId: responseModelId } : {}),
          },
        };
      }
      return undefined;
    },
  });
}
