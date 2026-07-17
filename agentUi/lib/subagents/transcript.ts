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
