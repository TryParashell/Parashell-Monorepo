export type TranscriptThoughtPart =
  | { kind: "text"; text: string }
  | { kind: "reasoning"; text: string }
  | { kind: "tool"; toolName: string; tooltip: string | null };

export type TranscriptEntry = {
  role: "user" | "assistant" | "system";
  parts: TranscriptThoughtPart[];
};

export function transcriptsEqual(
  a: TranscriptEntry[],
  b: TranscriptEntry[],
): boolean {
  if (a === b) return true;
  if (a.length !== b.length) return false;
  for (let i = 0; i < a.length; i += 1) {
    const entryA = a[i];
    const entryB = b[i];
    if (entryA.role !== entryB.role) return false;
    if (entryA.parts.length !== entryB.parts.length) return false;
    for (let j = 0; j < entryA.parts.length; j += 1) {
      const partA = entryA.parts[j];
      const partB = entryB.parts[j];
      if (partA.kind !== partB.kind) return false;
      if (partA.kind === "tool" && partB.kind === "tool") {
        if (partA.toolName !== partB.toolName) return false;
        if (partA.tooltip !== partB.tooltip) return false;
      } else if (partA.kind !== "tool" && partB.kind !== "tool") {
        if (partA.text !== partB.text) return false;
      }
    }
  }
  return true;
}

export function latestAssistantText(transcript: TranscriptEntry[]): string {
  for (let i = transcript.length - 1; i >= 0; i -= 1) {
    const entry = transcript[i];
    if (entry.role !== "assistant") continue;
    const text = entry.parts
      .filter(
        (part): part is Extract<TranscriptThoughtPart, { kind: "text" }> =>
          part.kind === "text",
      )
      .map((part) => part.text)
      .join("")
      .trim();
    if (text.length > 0) return text;
  }
  return "";
}

export function latestAssistantReasoning(
  transcript: TranscriptEntry[],
): string {
  for (let i = transcript.length - 1; i >= 0; i -= 1) {
    const entry = transcript[i];
    if (entry.role !== "assistant") continue;
    const text = entry.parts
      .filter(
        (part): part is Extract<TranscriptThoughtPart, { kind: "reasoning" }> =>
          part.kind === "reasoning",
      )
      .map((part) => part.text)
      .join("\n")
      .trim();
    if (text.length > 0) return text;
  }
  return "";
}

export function toolNamesUsed(transcript: TranscriptEntry[]): string[] {
  const names = new Set<string>();
  for (const entry of transcript) {
    if (entry.role !== "assistant") continue;
    for (const part of entry.parts) {
      if (part.kind === "tool") {
        names.add(part.toolName);
      }
    }
  }
  return [...names];
}

export const NO_FINAL_RESULT_NOTICE =
  "This subagent finished without writing a final answer, so no deliverable was produced.";

export function fallbackResultText(transcript: TranscriptEntry[]): string {
  const lines = [NO_FINAL_RESULT_NOTICE];
  const reasoning = latestAssistantReasoning(transcript);
  if (reasoning.length > 0) {
    lines.push(`Last recorded reasoning: ${reasoning}`);
  }
  const tools = toolNamesUsed(transcript);
  if (tools.length > 0) {
    lines.push(`Tools it called: ${tools.join(", ")}.`);
  }
  lines.push(
    "Treat the task as unfinished: re-run it with an explicit instruction to end with the requested deliverable as plain text.",
  );
  return lines.join("\n");
}

export function resultText(transcript: TranscriptEntry[]): string {
  const text = latestAssistantText(transcript);
  return text.length > 0 ? text : fallbackResultText(transcript);
}

export function transcriptToText(transcript: TranscriptEntry[]): string {
  const lines: string[] = [];
  for (const entry of transcript) {
    const rolePrefix =
      entry.role === "assistant"
        ? "Subagent"
        : entry.role === "user"
          ? "Task/Input"
          : "System";
    for (const part of entry.parts) {
      if (part.kind === "text" && part.text.trim().length > 0) {
        lines.push(`${rolePrefix}: ${part.text.trim()}`);
      } else if (part.kind === "reasoning" && part.text.trim().length > 0) {
        lines.push(`${rolePrefix} (reasoning): ${part.text.trim()}`);
      } else if (part.kind === "tool") {
        lines.push(
          `${rolePrefix} (tool): ${part.toolName}${
            part.tooltip ? ` — ${part.tooltip}` : ""
          }`,
        );
      }
    }
  }
  return lines.join("\n");
}
