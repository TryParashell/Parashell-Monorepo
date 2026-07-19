import type { UIMessageChunk } from "ai";

type UnknownRecord = Record<string, unknown>;
export type FinishMessageChunk = Extract<UIMessageChunk, { type: "finish" }>;

export type CompletedClientTiming = {
  chatId: string;
  messageId: string;
  timingId: string;
  clientTotalMs: number;
};

type ClientTimingStreamOptions = {
  startedAt: number;
  now?: () => number;
  onComplete?: (timing: CompletedClientTiming) => void;
};

function asRecord(value: unknown): UnknownRecord | null {
  return value !== null && typeof value === "object" && !Array.isArray(value)
    ? (value as UnknownRecord)
    : null;
}

export function toFiniteDuration(value: unknown): number | undefined {
  return typeof value === "number" && Number.isFinite(value) && value >= 0
    ? value
    : undefined;
}

export function getDisplayedTotalMs(custom: unknown): number | undefined {
  const record = asRecord(custom);
  if (!record) return undefined;
  return (
    toFiniteDuration(record.clientTotalMs) ?? toFiniteDuration(record.totalMs)
  );
}

export function calculateTokensPerSecond(
  outputTokens: unknown,
  serverTotalMs: unknown,
  ttftMs: unknown,
): number | undefined {
  const tokens = toFiniteDuration(outputTokens);
  const total = toFiniteDuration(serverTotalMs);
  if (tokens === undefined || total === undefined) return undefined;

  const ttft = toFiniteDuration(ttftMs);
  const generationMs = Math.max(total - (ttft ?? 0), 1);
  return tokens / (generationMs / 1000);
}

export function addClientTotalToFinishChunk(
  chunk: FinishMessageChunk,
  clientTotalMs: number,
): FinishMessageChunk;
export function addClientTotalToFinishChunk(
  chunk: UIMessageChunk,
  clientTotalMs: number,
): UIMessageChunk;
export function addClientTotalToFinishChunk(
  chunk: UIMessageChunk,
  clientTotalMs: number,
): UIMessageChunk {
  const duration = toFiniteDuration(clientTotalMs);
  if (chunk.type !== "finish" || duration === undefined) return chunk;

  const metadata = asRecord(chunk.messageMetadata) ?? {};
  const custom = asRecord(metadata.custom) ?? {};
  return {
    ...chunk,
    messageMetadata: {
      ...metadata,
      custom: {
        ...custom,
        clientTotalMs: duration,
      },
    },
  };
}

function getCustomString(
  metadata: unknown,
  key: string,
): string | undefined {
  const custom = asRecord(asRecord(metadata)?.custom);
  const value = custom?.[key];
  return typeof value === "string" && value.length > 0 ? value : undefined;
}

export function addClientTimingToStream(
  stream: ReadableStream<UIMessageChunk>,
  { startedAt, now = () => performance.now(), onComplete }: ClientTimingStreamOptions,
): ReadableStream<UIMessageChunk> {
  let messageId: string | undefined;
  let completedTiming: CompletedClientTiming | undefined;

  return stream.pipeThrough(
    new TransformStream<UIMessageChunk, UIMessageChunk>({
      transform(chunk, controller) {
        if (chunk.type === "start" && chunk.messageId) {
          messageId = chunk.messageId;
        }
        if (chunk.type === "finish") {
          const clientTotalMs = toFiniteDuration(now() - startedAt);
          controller.enqueue(
            clientTotalMs === undefined
              ? chunk
              : addClientTotalToFinishChunk(chunk, clientTotalMs),
          );

          const chatId = getCustomString(chunk.messageMetadata, "chatId");
          const timingId = getCustomString(chunk.messageMetadata, "timingId");
          if (
            clientTotalMs !== undefined &&
            chatId !== undefined &&
            messageId !== undefined &&
            timingId !== undefined
          ) {
            completedTiming = { chatId, messageId, timingId, clientTotalMs };
          }
          return;
        }
        controller.enqueue(chunk);
      },
      flush() {
        if (completedTiming && onComplete) {
          try {
            onComplete(completedTiming);
          } catch {
            // Timing persistence is best-effort and must not fail a completed chat.
          }
        }
      },
    }),
  );
}
