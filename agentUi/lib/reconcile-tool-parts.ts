import { generateId, type UIMessage } from "ai";

type MutablePart = Record<string, unknown> & { type: string };

const TERMINAL_TOOL_STATES = new Set(["output-available", "output-error"]);

const INTERRUPTED_TOOL_ERROR =
  "This tool call was interrupted before it returned a result. No output is available. Treat it as failed and continue.";

const MALFORMED_TOOL_ERROR =
  "This tool call was malformed and could not be executed. No output is available. Treat it as failed and continue.";

const FALLBACK_TOOL_NAME = "unknown_tool";

function isToolPart(part: MutablePart): boolean {
  return part.type === "dynamic-tool" || part.type.startsWith("tool-");
}

function isNonEmptyString(value: unknown): value is string {
  return typeof value === "string" && value.length > 0;
}

function failToolPart(part: MutablePart, errorText: string): MutablePart {
  const next: MutablePart = {
    ...part,
    state: "output-error",
    input: part.input === undefined ? {} : part.input,
    errorText,
  };
  delete next.output;
  return next;
}

function reconcileIdentity(part: MutablePart): MutablePart {
  let next = part;
  let malformed = false;

  if (!isNonEmptyString(next.toolCallId)) {
    next = { ...next, toolCallId: generateId() };
    malformed = true;
  }

  if (next.type === "dynamic-tool") {
    if (!isNonEmptyString(next.toolName)) {
      next = { ...next, toolName: FALLBACK_TOOL_NAME };
      malformed = true;
    }
  } else {
    const name = next.type.slice("tool-".length);
    if (name.length === 0) {
      next = { ...next, type: `tool-${FALLBACK_TOOL_NAME}` };
      malformed = true;
    }
  }

  return malformed ? failToolPart(next, MALFORMED_TOOL_ERROR) : next;
}

function reconcileState(part: MutablePart): MutablePart {
  const state = typeof part.state === "string" ? part.state : undefined;
  if (state !== undefined && TERMINAL_TOOL_STATES.has(state)) {
    return part;
  }
  const existingError = isNonEmptyString(part.errorText)
    ? part.errorText
    : INTERRUPTED_TOOL_ERROR;
  return {
    ...part,
    state: "output-error",
    input: part.input === undefined ? {} : part.input,
    errorText: existingError,
  };
}

function reconcilePart(part: MutablePart): MutablePart {
  if (!isToolPart(part)) {
    return part;
  }
  return reconcileState(reconcileIdentity(part));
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
