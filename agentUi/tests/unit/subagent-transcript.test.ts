import { describe, it } from "node:test";
import assert from "node:assert/strict";

import {
  latestAssistantText,
  transcriptToText,
  type TranscriptEntry,
} from "../../lib/subagents/transcript";

describe("latestAssistantText", () => {
  it("returns the most recent non-empty assistant text", () => {
    const transcript: TranscriptEntry[] = [
      { role: "user", parts: [{ kind: "text", text: "do the thing" }] },
      { role: "assistant", parts: [{ kind: "text", text: "first answer" }] },
      {
        role: "assistant",
        parts: [
          { kind: "reasoning", text: "thinking" },
          { kind: "text", text: "final answer" },
        ],
      },
    ];
    assert.equal(latestAssistantText(transcript), "final answer");
  });

  it("skips assistant turns that only contain tool or reasoning parts", () => {
    const transcript: TranscriptEntry[] = [
      { role: "assistant", parts: [{ kind: "text", text: "earlier" }] },
      {
        role: "assistant",
        parts: [{ kind: "tool", toolName: "run", tooltip: "Running thing" }],
      },
    ];
    assert.equal(latestAssistantText(transcript), "earlier");
  });

  it("returns an empty string when there is no assistant text", () => {
    const transcript: TranscriptEntry[] = [
      { role: "user", parts: [{ kind: "text", text: "hello" }] },
    ];
    assert.equal(latestAssistantText(transcript), "");
  });
});

describe("transcriptToText", () => {
  it("prefixes each part with its role and renders tool tooltips", () => {
    const transcript: TranscriptEntry[] = [
      { role: "user", parts: [{ kind: "text", text: "audit constraints" }] },
      {
        role: "assistant",
        parts: [
          { kind: "reasoning", text: "checking sketch" },
          { kind: "tool", toolName: "measure", tooltip: "Measuring bracket" },
          { kind: "text", text: "done" },
        ],
      },
    ];

    assert.equal(
      transcriptToText(transcript),
      [
        "Task/Input: audit constraints",
        "Subagent (reasoning): checking sketch",
        "Subagent (tool): measure — Measuring bracket",
        "Subagent: done",
      ].join("\n"),
    );
  });

  it("omits blank text and reasoning parts", () => {
    const transcript: TranscriptEntry[] = [
      {
        role: "assistant",
        parts: [
          { kind: "text", text: "   " },
          { kind: "tool", toolName: "noop", tooltip: null },
        ],
      },
    ];
    assert.equal(transcriptToText(transcript), "Subagent (tool): noop");
  });
});
