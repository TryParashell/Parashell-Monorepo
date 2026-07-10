import { describe, it, beforeEach, afterEach } from "node:test";
import assert from "node:assert/strict";

import { extractReadableError } from "../../lib/error-message";
import { createReasoningFetch } from "../../lib/openrouter-reasoning";
import { formatToolName } from "../../lib/tool-display";

describe("extractReadableError", () => {
  it("prefers nested provider messages over wrapper noise", () => {
    const message = extractReadableError({
      message: "Provider returned error",
      responseBody: JSON.stringify({
        error: {
          message: JSON.stringify({
            error: { message: "The selected model is unavailable." },
          }),
        },
      }),
    });

    assert.equal(message, "The selected model is unavailable.");
  });

  it("removes LiteLLM-style exception prefixes", () => {
    const message = extractReadableError({
      message: "BadRequestError - Please select a different model.",
    });

    assert.equal(message, "Please select a different model.");
  });

  it("walks cause and data payloads for readable messages", () => {
    const message = extractReadableError({
      data: { error: { message: "Data payload message" } },
      cause: { error: { message: "Cause payload message with more detail" } },
    });

    assert.equal(message, "Cause payload message with more detail");
  });

  it("falls back to a generic message for non-error values", () => {
    assert.equal(
      extractReadableError(42),
      "An unexpected error occurred while generating the response.",
    );
  });
});

describe("formatToolName", () => {
  const cases: Array<[string, string]> = [
    ["set_chat_name", "Set Chat Name"],
    ["suggest_follow_ups", "Suggest Follow Ups"],
    ["run", "Run"],
    ["multi__word", "Multi  Word"],
  ];

  for (const [input, expected] of cases) {
    it(`formats ${input} as ${expected}`, () => {
      assert.equal(formatToolName(input), expected);
    });
  }
});

describe("createReasoningFetch", () => {
  const originalFetch = globalThis.fetch;

  afterEach(() => {
    globalThis.fetch = originalFetch;
  });

  it("injects OpenRouter reasoning parameters and prompt id when reasoning is enabled", async () => {
    let capturedBody = "";
    globalThis.fetch = (async (_input: RequestInfo | URL, init?: RequestInit) => {
      capturedBody = String(init?.body ?? "");
      return new Response("{}", { headers: { "content-type": "application/json" } });
    }) as typeof fetch;

    const fetchWithReasoning = createReasoningFetch(true, "high");
    await fetchWithReasoning("https://example.test/chat", {
      method: "POST",
      body: JSON.stringify({ prompt_id: "old", reasoning_effort: "low", model: "x" }),
    });

    assert.deepEqual(JSON.parse(capturedBody), {
      model: "x",
      reasoning: { effort: "high" },
      prompt_id: "agent-prompt",
    });
  });

  it("injects prompt id and leaves reasoning absent when reasoning is disabled", async () => {
    let capturedBody = "";
    globalThis.fetch = (async (_input: RequestInfo | URL, init?: RequestInit) => {
      capturedBody = String(init?.body ?? "");
      return new Response("{}", { headers: { "content-type": "application/json" } });
    }) as typeof fetch;

    const fetchWithoutReasoning = createReasoningFetch(false, "medium");
    await fetchWithoutReasoning("https://example.test/chat", {
      method: "POST",
      body: JSON.stringify({ prompt_id: "old", model: "x" }),
    });

    assert.deepEqual(JSON.parse(capturedBody), {
      model: "x",
      prompt_id: "agent-prompt",
    });
  });

  it("wraps streamed reasoning deltas in think tags and reports final cost", async () => {
    const encoder = new TextEncoder();
    const chunks = [
      'data: {"choices":[{"index":0,"delta":{"reasoning":"hidden"}}]}\n',
      'data: {"choices":[{"index":0,"delta":{"content":"visible"}}],"usage":{"cost":0.0123}}\n',
      'data: [DONE]\n',
    ];
    const body = new ReadableStream<Uint8Array>({
      start(controller) {
        for (const chunk of chunks) controller.enqueue(encoder.encode(chunk));
        controller.close();
      },
    });
    let reportedCost: number | undefined;

    globalThis.fetch = (async () =>
      new Response(body, {
        headers: { "content-type": "text/event-stream" },
      })) as typeof fetch;

    const fetchWithReasoning = createReasoningFetch(true, "medium", (usd) => {
      reportedCost = usd;
    });
    const response = await fetchWithReasoning("https://example.test/stream", {
      method: "POST",
      body: JSON.stringify({ model: "x" }),
    });

    const text = await response.text();
    assert.match(text, /<think>hidden/);
    assert.match(text, /<\/think>visible/);
    assert.equal(reportedCost, 0.0123);
  });

  it("does not rewrite non-SSE responses", async () => {
    globalThis.fetch = (async () =>
      new Response(JSON.stringify({ ok: true }), {
        headers: { "content-type": "application/json" },
      })) as typeof fetch;

    const fetchWithReasoning = createReasoningFetch(true, "medium");
    const response = await fetchWithReasoning("https://example.test/json", {
      method: "POST",
      body: JSON.stringify({ model: "x" }),
    });

    assert.deepEqual(await response.json(), { ok: true });
  });
});
