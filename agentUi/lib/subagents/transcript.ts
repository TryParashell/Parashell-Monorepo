export type TranscriptThoughtPart =
  | { kind: "text"; text: string }
  | { kind: "reasoning"; text: string }
  | { kind: "tool"; toolName: string; tooltip: string | null };

export type TranscriptEntry = {
  role: "user" | "assistant" | "system";
  parts: TranscriptThoughtPart[];
};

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
