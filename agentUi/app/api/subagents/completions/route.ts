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
import { sanitizeModelMessages } from "@/lib/sanitize-model-messages";
import { buildToolModelOutputConverters } from "@/lib/tool-model-output";

import { extractReadableError } from "@/lib/error-message";
import {
  extractCreditMessage,
  isInsufficientCreditsError,
} from "@/lib/billing-error";
import { authenticateRequest } from "@/lib/auth/access-token";
import { resolveOpenAiBaseUrl } from "@/lib/hostcontrol";
import { captureError } from "@/lib/observability";
import {
  claimInjections,
  getBranchTranscript,
  getSubagent,
  saveSubagentMessages,
} from "@/lib/subagents/store.server";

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

const FINAL_REPORT_CONTRACT = [
  "Reporting contract:",
  "You are a subagent. Your parent agent only receives the text of your final message, never your reasoning or tool calls.",
  "Always end your run with a written message containing the complete deliverable you were asked for.",
  "Never finish with only tool calls or reasoning. If you run out of budget or cannot complete the task, still write a final message stating what you produced, what is missing, and why.",
].join("\n");

function composeSystem(subagentSystem: string): string {
  return `${subagentSystem.trim()}\n\n${FINAL_REPORT_CONTRACT}`;
}

export async function POST(req: Request): Promise<Response> {
  try {
    return await handleSubagentCompletion(req);
  } catch (error) {
    captureError(error, { route: "subagents/completions", op: "handler" });
    return new Response(
      JSON.stringify({ error: extractReadableError(error) }),
      { status: 500, headers: { "content-type": "application/json" } },
    );
  }
}

async function handleSubagentCompletion(req: Request): Promise<Response> {
  const auth = await authenticateRequest(req);
  if (!auth.ok) {
    return auth.response;
  }

  const userId = auth.userId;

  const {
    subagentId,
    message,
    parentId,
    tools,
  }: {
    subagentId?: string;
    message?: UIMessage;
    parentId?: string | null;
    tools?: Parameters<typeof frontendTools>[0];
  } = await req.json();

  if (typeof subagentId !== "string" || subagentId.length === 0) {
    return new Response(
      JSON.stringify({ error: "A subagentId is required." }),
      {
        status: 400,
        headers: { "content-type": "application/json" },
      },
    );
  }

  const subagent = await getSubagent(userId, subagentId);
  if (!subagent) {
    return new Response(
      JSON.stringify({ error: "You do not have access to this subagent." }),
      { status: 403, headers: { "content-type": "application/json" } },
    );
  }

  if (subagent.status === "killed") {
    return new Response(
      JSON.stringify({ error: "This subagent has been stopped." }),
      { status: 409, headers: { "content-type": "application/json" } },
    );
  }

  if (!message) {
    return new Response(JSON.stringify({ error: "No message to process." }), {
      status: 400,
      headers: { "content-type": "application/json" },
    });
  }

  const [ancestors, injections] = await Promise.all([
    getBranchTranscript(userId, subagentId, parentId ?? null),
    claimInjections(userId, subagentId),
  ]);
  const injectionMessages: UIMessage[] = injections.map((injection) => ({
    id: injection.id,
    role: "user",
    parts: [
      {
        type: "text",
        text: `[Context injected by the parent agent]\n${injection.content}`,
      },
    ],
  }));

  const uiMessages: UIMessage[] = [...ancestors, message, ...injectionMessages];

  await saveSubagentMessages(userId, subagentId, [
    { message, parentId: parentId ?? null },
    ...injectionMessages.map((injectionMessage, index) => ({
      message: injectionMessage,
      parentId: index === 0 ? message.id : injectionMessages[index - 1].id,
    })),
  ]);

  const effort: ReasoningEffort = VALID_EFFORTS.includes(
    subagent.reasoningEffort as ReasoningEffort,
  )
    ? (subagent.reasoningEffort as ReasoningEffort)
    : "medium";
  const reasoningEnabled = subagent.reasoningEffort !== "off";

  let openAiBaseUrl: string;
  try {
    openAiBaseUrl = await resolveOpenAiBaseUrl();
  } catch (err) {
    captureError(err, {
      route: "subagents/completions",
      op: "resolve-base-url",
    });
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

  const baseModel = openai.chat(subagent.modelId);
  const languageModel = reasoningEnabled
    ? wrapLanguageModel({
        model: baseModel,
        middleware: extractReasoningMiddleware({ tagName: "think" }),
      })
    : baseModel;

  const lastMessageId = uiMessages[uiMessages.length - 1].id;
  const previousMessageId =
    uiMessages.length >= 2 ? uiMessages[uiMessages.length - 2].id : null;

  const rawModelMessages = await offloadImagesInMessages(
    applyImageContextWindow(
      await convertToModelMessages(reconcileDanglingToolCalls(uiMessages), {
        tools: buildToolModelOutputConverters(uiMessages),
      }),
      { openAiDetail: isOpenAiModel(subagent.modelId) },
    ),
    { sub: userId, accessToken: auth.token },
  );
  const modelMessages = sanitizeModelMessages(rawModelMessages);
  if (modelMessages !== rawModelMessages) {
    captureError(
      new Error("Sanitized malformed model messages before streaming"),
      { route: "subagents/completions", op: "sanitize-messages", subagentId },
    );
  }

  const result = streamText({
    model: languageModel,
    system: composeSystem(subagent.systemPrompt),
    messages: modelMessages,
    providerOptions: { openai: { user: userId } },
    tools: { ...frontendTools(tools ?? {}) },
    stopWhen: stepCountIs(10),
  });

  return result.toUIMessageStreamResponse({
    sendReasoning: true,
    onError: (error) => {
      if (isInsufficientCreditsError(error)) {
        return extractCreditMessage(error);
      }
      captureError(error, { route: "subagents/completions", op: "stream" });
      return extractReadableError(error);
    },
    originalMessages: uiMessages,
    generateMessageId: generateId,
    onFinish: async ({ responseMessage }) => {
      const responseParentId =
        responseMessage.id === lastMessageId
          ? previousMessageId
          : lastMessageId;
      try {
        await saveSubagentMessages(userId, subagentId, [
          { message: responseMessage, parentId: responseParentId },
        ]);
      } catch (err) {
        console.error("[subagent] failed to persist response message", err);
        captureError(err, {
          route: "subagents/completions",
          op: "persist-response",
          subagentId,
        });
      }
    },
  });
}
