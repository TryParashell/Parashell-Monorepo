import { createOpenAI } from "@ai-sdk/openai";
import {
  streamText,
  convertToModelMessages,
  stepCountIs,
  wrapLanguageModel,
  extractReasoningMiddleware,
  generateId,
} from "ai";
import type { UIMessage } from "ai";
import { frontendTools } from "@assistant-ui/react-ai-sdk";

import {
  createReasoningFetch,
  type ReasoningEffort,
} from "@/lib/openrouter-reasoning";
import { applyImageContextWindow, isOpenAiModel } from "@/lib/image-context";
import { offloadImagesInMessages } from "@/lib/ephemeral-offload";
import { reconcileDanglingToolCalls } from "@/lib/reconcile-tool-parts";
import { buildToolModelOutputConverters } from "@/lib/tool-model-output";
import { RESUMABLE_STREAM_ID_HEADER } from "assistant-stream/resumable";

import { extractReadableError } from "@/lib/error-message";
import {
  extractCreditMessage,
  isInsufficientCreditsError,
} from "@/lib/billing-error";
import { authenticateRequest } from "@/lib/auth/access-token";
import {
  ensureChat,
  getBranchUiMessages,
  recordCompletionUsage,
  saveUiMessages,
  toUiBranchInputs,
} from "@/lib/chat-store.server";
import { resolveOpenAiBaseUrl } from "@/lib/hostcontrol";
import { resolveStreamingStatus } from "@/lib/http-response";
import { captureError } from "@/lib/observability";
import { sanitizeModelMessages } from "@/lib/sanitize-model-messages";
import { computeCompletionCostUsd } from "@/lib/model-pricing.server";
import {
  createOwnedStreamId,
  getResumableStreamContext,
} from "@/lib/resumable-stream";

export const runtime = "nodejs";
export const maxDuration = 300;

const VALID_EFFORTS: ReasoningEffort[] = [
  "minimal",
  "low",
  "medium",
  "high",
  "xhigh",
  "max",
];

const CHAT_TITLE_INSTRUCTION = `You have a tool named "set_chat_name". On the very first assistant turn of a new conversation, before or alongside your reply to the user's first message, you MUST call "set_chat_name" exactly once to title the chat. The "name" argument MUST be between 2 and 5 words (never more than 5), in Title Case, with no surrounding quotes or trailing punctuation. The "icon" argument MUST be a valid Phosphor icon name in PascalCase (for example "Rocket", "ChatCircle", "Code", "Brain", "Lightbulb"). Choose an icon that best represents the conversation topic. You may only set the chat name once per conversation; do not call this tool again after it has succeeded. Do not mention this tool or the chat title to the user.`;

const FOLLOW_UPS_INSTRUCTION = `You have a tool named "suggest_follow_ups". When you judge that the user is likely to have natural next questions, call it once at the very end of your turn to offer up to 3 short follow-up prompts. Calling it is optional: if there are no genuinely useful follow-ups, do not call it at all (0 is valid). Provide between 1 and 3 distinct questions, each phrased from the user's point of view and strictly 1 to 10 words long; the tool rejects anything outside those bounds. These suggestions are rendered as one-click prompts in the UI and are never shown as a tool call, so do not reference this tool or restate the questions in your written reply.`;

function composeSystem(system?: string): string {
  const instructions = `${CHAT_TITLE_INSTRUCTION}\n\n${FOLLOW_UPS_INSTRUCTION}`;
  if (system && system.trim().length > 0) {
    return `${system.trim()}\n\n${instructions}`;
  }
  return instructions;
}

type FinalUsage = {
  inputTokens?: number;
  outputTokens?: number;
  totalTokens?: number;
  reasoningTokens?: number;
  cachedInputTokens?: number;
};

function extractAssistantText(message: UIMessage): string {
  const parts = message.parts;
  if (!Array.isArray(parts)) {
    return "";
  }
  return parts
    .filter(
      (part): part is { type: "text"; text: string } =>
        part.type === "text" &&
        typeof (part as { text?: unknown }).text === "string",
    )
    .map((part) => part.text)
    .join("");
}

function toTokenCount(value: number | undefined): number | null {
  return typeof value === "number" && Number.isFinite(value) ? value : null;
}

export async function POST(req: Request): Promise<Response> {
  try {
    return await handleChat(req);
  } catch (error) {
    captureError(error, { route: "chat", op: "handler" });
    return new Response(
      JSON.stringify({ error: extractReadableError(error) }),
      { status: 500, headers: { "content-type": "application/json" } },
    );
  }
}

async function handleChat(req: Request): Promise<Response> {
  const auth = await authenticateRequest(req);
  if (!auth.ok) {
    return auth.response;
  }

  const userId = auth.userId;

  const {
    messages,
    message,
    chatId,
    mode,
    parentId,
    system,
    tools,
    model,
    reasoning,
    reasoningEffort,
  }: {
    messages?: UIMessage[];
    message?: UIMessage;
    chatId?: string;
    mode?: "append" | "full";
    parentId?: string | null;
    system?: string;
    tools?: Parameters<typeof frontendTools>[0];
    model?: string;
    reasoning?: boolean;
    reasoningEffort?: ReasoningEffort;
  } = await req.json();

  const effort: ReasoningEffort =
    reasoningEffort && VALID_EFFORTS.includes(reasoningEffort)
      ? reasoningEffort
      : "medium";

  const selectedModel =
    typeof model === "string" && model.trim().length > 0 ? model.trim() : null;
  if (!selectedModel) {
    return new Response(JSON.stringify({ error: "A model is required." }), {
      status: 400,
      headers: { "content-type": "application/json" },
    });
  }

  const reasoningEnabled = reasoning === true;

  let uiMessages: UIMessage[];
  if (typeof chatId === "string" && chatId.length > 0) {
    const owned = await ensureChat(userId, chatId);
    if (!owned) {
      return new Response(
        JSON.stringify({ error: "You do not have access to this chat." }),
        { status: 403, headers: { "content-type": "application/json" } },
      );
    }
    if (mode === "append" && message) {
      const ancestors = await getBranchUiMessages(
        userId,
        chatId,
        parentId ?? null,
      );
      uiMessages = [...ancestors, message];
      await saveUiMessages(userId, chatId, [
        { message, parentId: parentId ?? null },
      ]);
    } else {
      uiMessages = messages ?? [];
      await saveUiMessages(userId, chatId, toUiBranchInputs(uiMessages));
    }
  } else {
    uiMessages = messages ?? (message ? [message] : []);
  }

  if (uiMessages.length === 0) {
    return new Response(JSON.stringify({ error: "No messages to process." }), {
      status: 400,
      headers: { "content-type": "application/json" },
    });
  }

  const lastMessageId = uiMessages[uiMessages.length - 1].id;
  const previousMessageId =
    uiMessages.length >= 2 ? uiMessages[uiMessages.length - 2].id : null;

  let openAiBaseUrl: string;
  try {
    openAiBaseUrl = await resolveOpenAiBaseUrl();
  } catch (err) {
    captureError(err, { route: "chat", op: "resolve-base-url" });
    return new Response(
      JSON.stringify({
        error: `Could not resolve the completions API from HostControl: ${
          err instanceof Error ? err.message : String(err)
        }`,
      }),
      { status: 503, headers: { "content-type": "application/json" } },
    );
  }

  const openai = createOpenAI({
    apiKey: auth.token,
    baseURL: openAiBaseUrl,
    headers: {
      "X-Parashell-User-Id": userId,
      "X-Parashell-Auth-Provider": "workos",
    },
    fetch: createReasoningFetch(reasoningEnabled, effort),
  });

  const baseModel = openai.chat(selectedModel);

  const languageModel = reasoningEnabled
    ? wrapLanguageModel({
        model: baseModel,
        middleware: extractReasoningMiddleware({ tagName: "think" }),
      })
    : baseModel;

  const rawModelMessages = await offloadImagesInMessages(
    applyImageContextWindow(
      await convertToModelMessages(reconcileDanglingToolCalls(uiMessages), {
        tools: buildToolModelOutputConverters(uiMessages),
      }),
      {
        openAiDetail: isOpenAiModel(selectedModel),
      },
    ),
    { sub: userId, accessToken: auth.token },
  );
  const modelMessages = sanitizeModelMessages(rawModelMessages);
  if (modelMessages !== rawModelMessages) {
    captureError(
      new Error("Sanitized malformed model messages before streaming"),
      { route: "chat", op: "sanitize-messages", chatId },
    );
  }

  const startTime = Date.now();
  const timingId = generateId();
  let ttftMs: number | undefined;
  let responseModelId: string | undefined;
  let finalUsage: FinalUsage | undefined;

  const result = streamText({
    model: languageModel,
    system: composeSystem(system),
    messages: modelMessages,
    providerOptions: {
      openai: {
        user: userId,
      },
    },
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

  const uiResponse = result.toUIMessageStreamResponse({
    sendReasoning: true,
    onError: (error) => {
      if (isInsufficientCreditsError(error)) {
        return extractCreditMessage(error);
      }
      captureError(error, { route: "chat", op: "stream" });
      return extractReadableError(error);
    },
    originalMessages: uiMessages,
    generateMessageId: generateId,
    onFinish: async ({ responseMessage }) => {
      if (typeof chatId !== "string" || chatId.length === 0) return;
      const responseParentId =
        responseMessage.id === lastMessageId
          ? previousMessageId
          : lastMessageId;

      try {
        await saveUiMessages(userId, chatId, [
          { message: responseMessage, parentId: responseParentId },
        ]);
      } catch (err) {
        console.error("[chat] failed to persist response message", err);
        captureError(err, { route: "chat", op: "persist-response", chatId });
      }

      const usageModelId = responseModelId ?? selectedModel;
      const inputTokens = toTokenCount(finalUsage?.inputTokens);
      const outputTokens = toTokenCount(finalUsage?.outputTokens);

      let resolvedCostUsd: number | null = null;
      try {
        resolvedCostUsd = await computeCompletionCostUsd(
          auth.token,
          usageModelId,
          finalUsage,
        );
      } catch (err) {
        console.error("[chat] failed to compute completion cost", err);
        captureError(err, { route: "chat", op: "compute-cost", chatId });
      }

      if (
        inputTokens === null ||
        outputTokens === null ||
        resolvedCostUsd === null
      ) {
        console.error(
          "[chat] skipping completion_usage: missing definite usage or cost",
          {
            chatId,
            messageId: responseMessage.id,
            model: usageModelId,
            inputTokens,
            outputTokens,
            costUsd: resolvedCostUsd,
          },
        );
        return;
      }

      const totalTokens =
        toTokenCount(finalUsage?.totalTokens) ?? inputTokens + outputTokens;

      try {
        await recordCompletionUsage(userId, chatId, {
          messageId: responseMessage.id,
          parentId: responseParentId,
          modelId: usageModelId,
          inputTokens,
          outputTokens,
          totalTokens,
          reasoningTokens: toTokenCount(finalUsage?.reasoningTokens),
          cachedInputTokens: toTokenCount(finalUsage?.cachedInputTokens),
          costUsd: resolvedCostUsd,
          text: extractAssistantText(responseMessage),
        });
      } catch (err) {
        console.error("[chat] failed to record authoritative usage", err);
        captureError(err, { route: "chat", op: "record-usage", chatId });
      }
    },
    messageMetadata: ({ part }) => {
      if (part.type === "finish-step") {
        responseModelId = part.response.modelId;
        return undefined;
      }
      if (part.type === "finish") {
        finalUsage = part.totalUsage as FinalUsage;
        return {
          custom: {
            usage: part.totalUsage,
            timingId,
            ...(typeof chatId === "string" && chatId.length > 0
              ? { chatId }
              : {}),
            totalMs: Date.now() - startTime,
            ...(ttftMs !== undefined ? { ttftMs } : {}),
            ...(responseModelId ? { modelId: responseModelId } : {}),
          },
        };
      }
      return undefined;
    },
  });

  const sourceBody = uiResponse.body;
  if (!sourceBody) {
    return uiResponse;
  }

  const streamId = createOwnedStreamId(userId);
  const resumableContext = await getResumableStreamContext();
  const resumableStream = await resumableContext.run(
    streamId,
    () => sourceBody,
  );

  const headers = new Headers(uiResponse.headers);
  headers.set(RESUMABLE_STREAM_ID_HEADER, streamId);

  return new Response(resumableStream, {
    status: resolveStreamingStatus(uiResponse.status),
    headers,
  });
}
