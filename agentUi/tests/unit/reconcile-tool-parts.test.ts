import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { convertToModelMessages, type UIMessage } from "ai";

import { reconcileDanglingToolCalls } from "../../lib/reconcile-tool-parts";

type LoosePart = Record<string, unknown> & { type: string };

function assistantWithParts(parts: LoosePart[]): UIMessage {
  return {
    id: "assistant-1",
    role: "assistant",
    parts: parts as unknown as UIMessage["parts"],
  };
}

function firstToolPart(message: UIMessage): LoosePart {
  const parts = message.parts as unknown as LoosePart[];
  const part = parts.find(
    (candidate) =>
      candidate.type === "dynamic-tool" || candidate.type.startsWith("tool-"),
  );
  assert.ok(part, "expected a tool part");
  return part as LoosePart;
}

describe("reconcileDanglingToolCalls identity repair", () => {
  it("fails a static tool part missing a toolCallId and synthesizes one", () => {
    const message = assistantWithParts([
      {
        type: "tool-search",
        state: "output-available",
        input: { query: "hi" },
        output: { hits: 1 },
      },
    ]);

    const [reconciled] = reconcileDanglingToolCalls([message]);
    const part = firstToolPart(reconciled);

    assert.equal(typeof part.toolCallId, "string");
    assert.ok((part.toolCallId as string).length > 0);
    assert.equal(part.state, "output-error");
    assert.equal(typeof part.errorText, "string");
    assert.equal(part.output, undefined);
  });

  it("repairs a dynamic tool part missing a toolName", () => {
    const message = assistantWithParts([
      {
        type: "dynamic-tool",
        toolCallId: "call_1",
        state: "output-available",
        input: {},
        output: { ok: true },
      },
    ]);

    const [reconciled] = reconcileDanglingToolCalls([message]);
    const part = firstToolPart(reconciled);

    assert.equal(part.toolName, "unknown_tool");
    assert.equal(part.toolCallId, "call_1");
    assert.equal(part.state, "output-error");
  });

  it("repairs an empty static tool name", () => {
    const message = assistantWithParts([
      {
        type: "tool-",
        toolCallId: "call_2",
        state: "output-available",
        input: {},
        output: {},
      },
    ]);

    const [reconciled] = reconcileDanglingToolCalls([message]);
    const part = firstToolPart(reconciled);

    assert.equal(part.type, "tool-unknown_tool");
    assert.equal(part.state, "output-error");
  });

  it("leaves a well-formed terminal tool part unchanged", () => {
    const messages = [
      assistantWithParts([
        {
          type: "tool-search",
          toolCallId: "call_3",
          state: "output-available",
          input: { query: "hi" },
          output: { hits: 2 },
        },
      ]),
    ];

    const reconciled = reconcileDanglingToolCalls(messages);
    assert.equal(reconciled[0], messages[0]);
  });

  it("marks a non-terminal tool part as interrupted", () => {
    const message = assistantWithParts([
      {
        type: "tool-search",
        toolCallId: "call_4",
        state: "input-available",
        input: { query: "hi" },
      },
    ]);

    const [reconciled] = reconcileDanglingToolCalls([message]);
    const part = firstToolPart(reconciled);

    assert.equal(part.state, "output-error");
    assert.match(part.errorText as string, /interrupted/);
  });

  it("produces model messages that convert without throwing for malformed parts", async () => {
    const messages = [
      assistantWithParts([
        { type: "text", text: "before" },
        {
          type: "dynamic-tool",
          state: "output-available",
          input: { a: 1 },
          output: { b: 2 },
        },
      ]),
    ];

    const reconciled = reconcileDanglingToolCalls(messages);
    const modelMessages = await convertToModelMessages(reconciled);

    const toolCalls: LoosePart[] = [];
    for (const entry of modelMessages) {
      if (!Array.isArray(entry.content)) continue;
      for (const part of entry.content as unknown as LoosePart[]) {
        if (part.type === "tool-call") toolCalls.push(part);
      }
    }

    const toolCall = toolCalls[0];
    assert.ok(toolCall, "expected a converted tool-call part");
    assert.equal(typeof toolCall.toolCallId, "string");
    assert.equal(typeof toolCall.toolName, "string");
  });
});
