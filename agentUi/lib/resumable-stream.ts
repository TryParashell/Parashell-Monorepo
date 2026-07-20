import { randomUUID } from "node:crypto";
import { after } from "next/server";
import {
  createInMemoryResumableStreamStore,
  createResumableStreamContext,
  type ResumableStreamContext,
  type ResumableStreamStore,
} from "assistant-stream/resumable";
import type { NodeRedisLike } from "assistant-stream/resumable/redis";

import { captureError } from "@/lib/observability";

const STREAM_TTL_MS = 60 * 60 * 1000;

type ResumableGlobal = {
  __parashellResumableContext?: Promise<ResumableStreamContext>;
};

const resumableGlobal = globalThis as unknown as ResumableGlobal;

async function createStore(): Promise<ResumableStreamStore> {
  const redisUrl = process.env.REDIS_URL?.trim();
  if (!redisUrl) {
    return createInMemoryResumableStreamStore({ defaultTtlMs: STREAM_TTL_MS });
  }

  const [{ createClient }, { createRedisResumableStreamStore }] =
    await Promise.all([
      import("redis"),
      import("assistant-stream/resumable/redis"),
    ]);
  const client = createClient({ url: redisUrl });
  client.on("error", (error) => {
    console.error("[resumable-stream] redis client error", error);
    captureError(error, { module: "resumable-stream", op: "redis-client" });
  });
  await client.connect();
  return createRedisResumableStreamStore(client as unknown as NodeRedisLike, {
    defaultTtlMs: STREAM_TTL_MS,
  });
}

async function buildContext(): Promise<ResumableStreamContext> {
  const store = await createStore();
  return createResumableStreamContext({
    store,
    ttlMs: STREAM_TTL_MS,
    waitUntil: (promise) => {
      after(promise);
    },
  });
}

export function getResumableStreamContext(): Promise<ResumableStreamContext> {
  if (!resumableGlobal.__parashellResumableContext) {
    resumableGlobal.__parashellResumableContext = buildContext().catch(
      (error) => {
        resumableGlobal.__parashellResumableContext = undefined;
        captureError(error, {
          module: "resumable-stream",
          op: "build-context",
        });
        throw error;
      },
    );
  }
  return resumableGlobal.__parashellResumableContext;
}

function encodeOwner(userId: string): string {
  return Buffer.from(userId, "utf8").toString("base64url");
}

export function createOwnedStreamId(userId: string): string {
  return `${encodeOwner(userId)}.${randomUUID()}`;
}

export function streamIdBelongsToUser(
  streamId: string,
  userId: string,
): boolean {
  const separator = streamId.indexOf(".");
  if (separator <= 0) {
    return false;
  }
  const ownerSegment = streamId.slice(0, separator);
  try {
    const decoded = Buffer.from(ownerSegment, "base64url").toString("utf8");
    return decoded === userId;
  } catch {
    return false;
  }
}
