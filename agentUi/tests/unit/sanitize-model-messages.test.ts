import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { modelMessageSchema, type ModelMessage } from "ai";

import { sanitizeModelMessages } from "../../lib/sanitize-model-messages";

function allValid(messages: ModelMessage[]): boolean {
  return messages.every((m) => modelMessageSchema.safeParse(m).success);
}

describe("sanitizeModelMessages", () => {
  it("returns the same reference when every message is valid", () => {
    const messages: ModelMessage[] = [
      { role: "system", content: "be helpful" },
      { role: "user", content: [{ type: "text", text: "hi" }] },
      {
        role: "assistant",
        content: [
          { type: "text", text: "hello" },
          {
            type: "tool-call",
            toolCallId: "call_1",
            toolName: "search",
            input: { q: "x" },
          },
        ],
      },
      {
        role: "tool",
        content: [
          {
            type: "tool-result",
            toolCallId: "call_1",
            toolName: "search",
            output: { type: "json", value: { hits: 1 } },
          },
        ],
      },
    ];
    assert.equal(sanitizeModelMessages(messages), messages);
  });

  it("repairs a tool-result with a malformed output into an error-text result", () => {
    const messages = [
      {
        role: "assistant",
        content: [
          {
            type: "tool-call",
            toolCallId: "call_2",
            toolName: "run",
            input: {},
          },
        ],
      },
      {
        role: "tool",
        content: [
          {
            type: "tool-result",
            toolCallId: "call_2",
            toolName: "run",
            output: { type: "nonsense", value: () => 1 },
          },
        ],
      },
    ] as unknown as ModelMessage[];

    const result = sanitizeModelMessages(messages);
    assert.notEqual(result, messages);
    assert.ok(allValid(result));

    const toolMessage = result.find((m) => m.role === "tool");
    assert.ok(toolMessage);
    const part = (toolMessage as { content: Array<Record<string, unknown>> })
      .content[0];
    assert.equal(part.toolCallId, "call_2");
    assert.equal(part.toolName, "run");
    assert.deepEqual(part.output, {
      type: "error-text",
      value:
        "This tool result was malformed and could not be included verbatim. Treat it as failed and continue.",
    });
  });

  it("drops an invalid content part but keeps valid siblings", () => {
    const messages = [
      {
        role: "assistant",
        content: [
          { type: "text", text: "keep me" },
          { type: "file", mediaType: 123 },
        ],
      },
    ] as unknown as ModelMessage[];

    const result = sanitizeModelMessages(messages);
    assert.ok(allValid(result));
    const assistant = result[0] as { content: Array<Record<string, unknown>> };
    assert.equal(assistant.content.length, 1);
    assert.equal(assistant.content[0].type, "text");
  });

  it("keeps the assistant tool-call so pairing survives when only the result is malformed", () => {
    const messages = [
      {
        role: "assistant",
        content: [
          {
            type: "tool-call",
            toolCallId: "call_3",
            toolName: "fetch",
            input: {},
          },
        ],
      },
      {
        role: "tool",
        content: [
          {
            type: "tool-result",
            toolCallId: "call_3",
            toolName: "fetch",
            output: undefined,
          },
        ],
      },
    ] as unknown as ModelMessage[];

    const result = sanitizeModelMessages(messages);
    assert.ok(allValid(result));
    const callIds = new Set<string>();
    const resultIds = new Set<string>();
    for (const message of result) {
      if (!Array.isArray(message.content)) continue;
      for (const part of message.content as Array<Record<string, unknown>>) {
        if (part.type === "tool-call") callIds.add(part.toolCallId as string);
        if (part.type === "tool-result")
          resultIds.add(part.toolCallId as string);
      }
    }
    assert.ok(callIds.has("call_3"));
    assert.ok(resultIds.has("call_3"));
  });
});
