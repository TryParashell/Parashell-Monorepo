import { describe, it } from "node:test";
import assert from "node:assert/strict";
import type { UIMessageChunk } from "ai";

import {
  addClientTimingToStream,
  addClientTotalToFinishChunk,
  calculateTokensPerSecond,
  getDisplayedTotalMs,
  type FinishMessageChunk,
} from "../../lib/chat-timing";

async function readChunks(
  stream: ReadableStream<UIMessageChunk>,
): Promise<UIMessageChunk[]> {
  const chunks: UIMessageChunk[] = [];
  const reader = stream.getReader();
  while (true) {
    const { done, value } = await reader.read();
    if (done) return chunks;
    chunks.push(value);
  }
}

describe("chat timing", () => {
  it("adds an end-to-end total without replacing server timing metadata", () => {
    const finish: FinishMessageChunk = {
      type: "finish",
      finishReason: "stop",
      messageMetadata: {
        trace: "keep",
        custom: {
          chatId: "chat-1",
          timingId: "timing-1",
          totalMs: 1_000,
          ttftMs: 250,
          costUsd: 0.01,
        },
      },
    };

    const result = addClientTotalToFinishChunk(finish, 1_180);
    assert.notEqual(result, finish);
    assert.deepEqual(result.messageMetadata, {
      trace: "keep",
      custom: {
        chatId: "chat-1",
        timingId: "timing-1",
        totalMs: 1_000,
        ttftMs: 250,
        costUsd: 0.01,
        clientTotalMs: 1_180,
      },
    });
    assert.equal(
      (finish.messageMetadata as { custom: Record<string, unknown> }).custom
        .clientTotalMs,
      undefined,
    );
  });

  it("prefers the valid client total and falls back to the server total", () => {
    assert.equal(
      getDisplayedTotalMs({ clientTotalMs: 1_180, totalMs: 1_000 }),
      1_180,
    );
    assert.equal(
      getDisplayedTotalMs({ clientTotalMs: Number.NaN, totalMs: 1_000 }),
      1_000,
    );
    assert.equal(getDisplayedTotalMs({ clientTotalMs: -1 }), undefined);
  });

  it("keeps TPS based on server generation time", () => {
    assert.equal(calculateTokensPerSecond(75, 1_000, 250), 100);
    assert.equal(calculateTokensPerSecond(75, undefined, 250), undefined);
  });

  it("measures finish arrival and waits for closure before persisting timing", async () => {
    const chunks: UIMessageChunk[] = [
      { type: "start", messageId: "message-1" },
      { type: "text-start", id: "text-1" },
      { type: "text-delta", id: "text-1", delta: "Hello" },
      { type: "text-end", id: "text-1" },
      {
        type: "finish",
        finishReason: "stop",
        messageMetadata: {
          custom: {
            chatId: "chat-1",
            timingId: "timing-1",
            totalMs: 1_000,
          },
        },
      },
    ];
    const source = new ReadableStream<UIMessageChunk>({
      start(controller) {
        for (const chunk of chunks) controller.enqueue(chunk);
        controller.close();
      },
    });
    const completed: unknown[] = [];

    const result = await readChunks(
      addClientTimingToStream(source, {
        startedAt: 100,
        now: () => 1_280,
        onComplete: (timing) => completed.push(timing),
      }),
    );

    assert.deepEqual(result.map((chunk) => chunk.type), [
      "start",
      "text-start",
      "text-delta",
      "text-end",
      "finish",
    ]);
    const finish = result.find((chunk) => chunk.type === "finish");
    assert.equal(
      getDisplayedTotalMs(
        (finish?.messageMetadata as { custom?: unknown } | undefined)?.custom,
      ),
      1_180,
    );
    assert.deepEqual(completed, [
      {
        chatId: "chat-1",
        messageId: "message-1",
        timingId: "timing-1",
        clientTotalMs: 1_180,
      },
    ]);
  });

  it("defers the persistence callback until after the source stream closes", async () => {
    let sourceController: ReadableStreamDefaultController<UIMessageChunk> | undefined;
    const source = new ReadableStream<UIMessageChunk>({
      start(controller) {
        sourceController = controller;
        controller.enqueue({ type: "start", messageId: "message-1" });
        controller.enqueue({
          type: "finish",
          finishReason: "stop",
          messageMetadata: {
            custom: {
              chatId: "chat-1",
              timingId: "timing-1",
              totalMs: 1_000,
            },
          },
        });
      },
    });
    const completed: unknown[] = [];
    const reader = addClientTimingToStream(source, {
      startedAt: 100,
      now: () => 1_280,
      onComplete: (timing) => completed.push(timing),
    }).getReader();

    assert.equal((await reader.read()).value?.type, "start");
    const finish = (await reader.read()).value;
    assert.equal(finish?.type, "finish");
    assert.equal(
      getDisplayedTotalMs(
        finish?.type === "finish"
          ? (finish.messageMetadata as { custom?: unknown } | undefined)?.custom
          : undefined,
      ),
      1_180,
    );
    assert.deepEqual(completed, []);

    sourceController?.close();
    assert.equal((await reader.read()).done, true);
    assert.equal(completed.length, 1);
  });

  it("does not report timing for aborted streams", async () => {
    const completed: unknown[] = [];
    const source = new ReadableStream<UIMessageChunk>({
      start(controller) {
        controller.enqueue({ type: "abort", reason: "cancelled" });
        controller.close();
      },
    });

    const result = await readChunks(
      addClientTimingToStream(source, {
        startedAt: 0,
        now: () => 100,
        onComplete: (timing) => completed.push(timing),
      }),
    );

    assert.deepEqual(result, [{ type: "abort", reason: "cancelled" }]);
    assert.deepEqual(completed, []);
  });
});
