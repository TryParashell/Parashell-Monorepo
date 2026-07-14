import type { UIMessage } from "ai";

type MutablePart = Record<string, unknown> & { type: string };

const TERMINAL_TOOL_STATES = new Set(["output-available", "output-error"]);

const INTERRUPTED_TOOL_ERROR =
  "This tool call was interrupted before it returned a result. No output is available. Treat it as failed and continue.";

function isToolPart(part: MutablePart): boolean {
  return part.type === "dynamic-tool" || part.type.startsWith("tool-");
}

function reconcilePart(part: MutablePart): MutablePart {
  if (!isToolPart(part)) {
    return part;
  }
  const state = typeof part.state === "string" ? part.state : undefined;
  if (state !== undefined && TERMINAL_TOOL_STATES.has(state)) {
    return part;
  }
  const existingError =
    typeof part.errorText === "string" && part.errorText.length > 0
      ? part.errorText
      : INTERRUPTED_TOOL_ERROR;
  return {
    ...part,
    state: "output-error",
    input: part.input === undefined ? {} : part.input,
    errorText: existingError,
  };
}

export function reconcileDanglingToolCalls(messages: UIMessage[]): UIMessage[] {
  let changed = false;
  const result = messages.map((message) => {
    const parts = Array.isArray(message.parts) ? message.parts : null;
    if (!parts) {
      return message;
    }
    let messageChanged = false;
    const nextParts = parts.map((rawPart) => {
      if (!rawPart || typeof rawPart !== "object") {
        return rawPart;
      }
      const part = rawPart as MutablePart;
      if (typeof part.type !== "string") {
        return rawPart;
      }
      const reconciled = reconcilePart(part);
      if (reconciled !== part) {
        messageChanged = true;
      }
      return reconciled;
    });
    if (!messageChanged) {
      return message;
    }
    changed = true;
    return { ...message, parts: nextParts } as UIMessage;
  });
  return changed ? result : messages;
}
