import {
  assistantModelMessageSchema,
  modelMessageSchema,
  toolModelMessageSchema,
  userModelMessageSchema,
  type ModelMessage,
} from "ai";

const MALFORMED_TOOL_OUTPUT_NOTE =
  "This tool result was malformed and could not be included verbatim. Treat it as failed and continue.";

type PartSchema = { safeParse: (value: unknown) => { success: boolean } };

type LooseMessage = { role: string; content: unknown } & Record<
  string,
  unknown
>;

function isValidMessage(message: unknown): boolean {
  return modelMessageSchema.safeParse(message).success;
}

function partIsValid(schema: PartSchema, role: string, part: unknown): boolean {
  return schema.safeParse({ role, content: [part] }).success;
}

function repairToolResultPart(part: unknown): Record<string, unknown> | null {
  if (!part || typeof part !== "object") {
    return null;
  }
  const record = part as Record<string, unknown>;
  if (record.type !== "tool-result") {
    return null;
  }
  const toolCallId =
    typeof record.toolCallId === "string" && record.toolCallId.length > 0
      ? record.toolCallId
      : null;
  const toolName =
    typeof record.toolName === "string" && record.toolName.length > 0
      ? record.toolName
      : null;
  if (!toolCallId || !toolName) {
    return null;
  }
  return {
    type: "tool-result",
    toolCallId,
    toolName,
    output: { type: "error-text", value: MALFORMED_TOOL_OUTPUT_NOTE },
  };
}

function repairArrayMessage(
  message: LooseMessage,
  schema: PartSchema,
): ModelMessage | null {
  const content = Array.isArray(message.content) ? message.content : [];
  const kept: unknown[] = [];
  for (const part of content) {
    if (partIsValid(schema, message.role, part)) {
      kept.push(part);
      continue;
    }
    if (message.role === "tool") {
      const repaired = repairToolResultPart(part);
      if (repaired) {
        kept.push(repaired);
      }
    }
  }
  const candidate = { ...message, content: kept } as ModelMessage;
  return isValidMessage(candidate) ? candidate : null;
}

function extractText(message: LooseMessage): string {
  const content = message.content;
  if (typeof content === "string") {
    return content;
  }
  if (!Array.isArray(content)) {
    return "";
  }
  const texts: string[] = [];
  for (const part of content) {
    if (
      part &&
      typeof part === "object" &&
      (part as { type?: unknown }).type === "text" &&
      typeof (part as { text?: unknown }).text === "string"
    ) {
      texts.push((part as { text: string }).text);
    }
  }
  return texts.join("");
}

function repairMessage(message: LooseMessage): ModelMessage | null {
  switch (message.role) {
    case "assistant":
      return repairArrayMessage(message, assistantModelMessageSchema);
    case "tool":
      return repairArrayMessage(message, toolModelMessageSchema);
    case "user":
      return repairArrayMessage(message, userModelMessageSchema);
    case "system": {
      const candidate = {
        role: "system",
        content: extractText(message),
      } as ModelMessage;
      return isValidMessage(candidate) ? candidate : null;
    }
    default:
      return null;
  }
}

export function sanitizeModelMessages(
  messages: ModelMessage[],
): ModelMessage[] {
  let changed = false;
  const result: ModelMessage[] = [];
  for (const message of messages) {
    if (isValidMessage(message)) {
      result.push(message);
      continue;
    }
    changed = true;
    const repaired = repairMessage(message as unknown as LooseMessage);
    if (repaired) {
      result.push(repaired);
    }
  }
  return changed ? result : messages;
}
