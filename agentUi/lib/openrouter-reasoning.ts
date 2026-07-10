export type ReasoningEffort =
  "minimal" | "low" | "medium" | "high" | "xhigh" | "max";

type StreamChoiceDelta = {
  content?: string | null;
  reasoning?: string | null;
  reasoning_content?: string | null;
  tool_calls?: unknown[] | null;
  [key: string]: unknown;
};

type StreamChoice = {
  index?: number;
  delta?: StreamChoiceDelta | null;
  finish_reason?: string | null;
  [key: string]: unknown;
};

type StreamUsage = {
  cost?: number | null;
  [key: string]: unknown;
};

type StreamChunk = {
  choices?: StreamChoice[];
  usage?: StreamUsage | null;
  [key: string]: unknown;
};

function extractUsageCost(chunk: StreamChunk): number | undefined {
  const usage = chunk.usage;
  if (!usage || typeof usage !== "object") return undefined;
  const cost = usage.cost;
  return typeof cost === "number" && Number.isFinite(cost) ? cost : undefined;
}

function injectReasoningParam(
  bodyText: string,
  effort: ReasoningEffort,
): string {
  try {
    const parsed = JSON.parse(bodyText) as Record<string, unknown>;
    parsed.reasoning = { effort };
    delete parsed.reasoning_effort;
    delete parsed.prompt_id;
    parsed.prompt_id = "agent-prompt";
    return JSON.stringify(parsed);
  } catch {
    return bodyText;
  }
}

function injectPromptId(bodyText: string): string {
  try {
    const parsed = JSON.parse(bodyText) as Record<string, unknown>;
    delete parsed.prompt_id;
    parsed.prompt_id = "agent-prompt";
    return JSON.stringify(parsed);
  } catch {
    return bodyText;
  }
}

function rewriteChunk(
  chunk: StreamChunk,
  reasoningOpen: Map<number, boolean>,
): StreamChunk {
  const choices = chunk.choices;
  if (!Array.isArray(choices)) return chunk;

  for (const choice of choices) {
    const index = typeof choice.index === "number" ? choice.index : 0;
    const delta = choice.delta;

    if (!delta || typeof delta !== "object") {
      if (reasoningOpen.get(index)) {
        choice.delta = { content: "</think>" };
        reasoningOpen.set(index, false);
      }
      continue;
    }

    const reasoningText =
      (typeof delta.reasoning === "string" && delta.reasoning) ||
      (typeof delta.reasoning_content === "string" &&
        delta.reasoning_content) ||
      "";
    const contentText = typeof delta.content === "string" ? delta.content : "";
    const hasToolCalls =
      Array.isArray(delta.tool_calls) && delta.tool_calls.length > 0;
    const hasFinish =
      typeof choice.finish_reason === "string" && choice.finish_reason !== null;

    delete delta.reasoning;
    delete delta.reasoning_content;

    let rewritten = "";

    if (reasoningText) {
      if (!reasoningOpen.get(index)) {
        rewritten += "<think>";
        reasoningOpen.set(index, true);
      }
      rewritten += reasoningText;
    }

    if (contentText || hasToolCalls || hasFinish) {
      if (reasoningOpen.get(index)) {
        rewritten += "</think>";
        reasoningOpen.set(index, false);
      }
      rewritten += contentText;
    }

    if (reasoningText || contentText || reasoningOpen.get(index) === false) {
      delta.content = rewritten;
    }
  }

  return chunk;
}

function createSseReasoningTransform(
  reasoning: boolean,
  onFinalCost: (usd: number | undefined) => void,
): TransformStream<Uint8Array, Uint8Array> {
  const decoder = new TextDecoder();
  const encoder = new TextEncoder();
  const reasoningOpen = new Map<number, boolean>();
  let buffer = "";
  let lastCost: number | undefined;

  const transformLine = (line: string): string => {
    if (!line.startsWith("data:")) return line;

    const payload = line.slice(5).trim();
    if (payload === "" || payload === "[DONE]") return line;

    let parsed: StreamChunk;
    try {
      parsed = JSON.parse(payload) as StreamChunk;
    } catch {
      return line;
    }

    const cost = extractUsageCost(parsed);
    if (cost !== undefined) {
      lastCost = cost;
    }

    if (!reasoning) return line;

    const rewritten = rewriteChunk(parsed, reasoningOpen);
    return `data: ${JSON.stringify(rewritten)}`;
  };

  return new TransformStream<Uint8Array, Uint8Array>({
    transform(chunk, controller) {
      buffer += decoder.decode(chunk, { stream: true });
      const lines = buffer.split("\n");
      buffer = lines.pop() ?? "";

      const out = lines.map(transformLine).join("\n") + "\n";
      controller.enqueue(encoder.encode(out));
    },
    flush(controller) {
      if (buffer.length > 0) {
        controller.enqueue(encoder.encode(transformLine(buffer)));
      }
      onFinalCost(lastCost);
    },
  });
}

export function createReasoningFetch(
  reasoning: boolean,
  effort: ReasoningEffort,
  onCost?: (usd: number) => void,
): typeof fetch {
  return async (input, init) => {
    let nextInit = init;

    if (init && typeof init.body === "string") {
      if (reasoning) {
        nextInit = { ...init, body: injectReasoningParam(init.body, effort) };
      } else {
        nextInit = { ...init, body: injectPromptId(init.body) };
      }
    }

    const response = await fetch(input as RequestInfo, nextInit);

    const isSse = (response.headers.get("content-type") ?? "").includes(
      "text/event-stream",
    );
    if (!isSse || !response.body) {
      return response;
    }

    const transformed = response.body.pipeThrough(
      createSseReasoningTransform(reasoning, (usd) => {
        if (usd !== undefined) {
          onCost?.(usd);
        }
      }),
    );

    return new Response(transformed, {
      status: response.status,
      statusText: response.statusText,
      headers: response.headers,
    });
  };
}
