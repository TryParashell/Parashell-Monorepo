import {
  ExportedMessageRepository,
  bindExternalStoreMessage,
  type ThreadMessageLike,
} from "@assistant-ui/react";
import type { UIMessage } from "ai";

export type StoredUiMessage = {
  id: string;
  parentId: string | null;
  message: UIMessage;
};

export type StoredUiRepository = {
  headId: string | null;
  messages: StoredUiMessage[];
};

type ThreadContentPart = NonNullable<
  Exclude<ThreadMessageLike["content"], string>
>[number];

type PartRecord = Record<string, unknown> & { type: string };

function asRecord(value: unknown): Record<string, unknown> | null {
  return value && typeof value === "object"
    ? (value as Record<string, unknown>)
    : null;
}

function stringifyArgs(input: unknown): string {
  if (typeof input === "string") return input;
  if (input === undefined) return "";
  try {
    return JSON.stringify(input);
  } catch {
    return "";
  }
}

function toToolCallPart(part: PartRecord, toolName: string): ThreadContentPart {
  const state = typeof part.state === "string" ? part.state : undefined;
  const isError = state === "output-error";
  const result =
    part.output !== undefined
      ? part.output
      : isError && typeof part.errorText === "string"
        ? part.errorText
        : undefined;
  return {
    type: "tool-call",
    toolCallId: typeof part.toolCallId === "string" ? part.toolCallId : "",
    toolName,
    args: (asRecord(part.input) ?? {}) as Record<string, unknown>,
    argsText: stringifyArgs(part.input),
    ...(result !== undefined ? { result } : {}),
    ...(isError ? { isError: true } : {}),
  } as ThreadContentPart;
}

function toContentPart(part: PartRecord): ThreadContentPart | null {
  const type = part.type;

  if (type === "text") {
    return { type: "text", text: String(part.text ?? "") };
  }
  if (type === "reasoning") {
    return { type: "reasoning", text: String(part.text ?? "") };
  }
  if (type === "dynamic-tool") {
    return toToolCallPart(
      part,
      typeof part.toolName === "string" ? part.toolName : "tool",
    );
  }
  if (type.startsWith("tool-")) {
    return toToolCallPart(part, type.slice("tool-".length));
  }
  if (type === "file") {
    return {
      type: "file",
      data: String(part.url ?? ""),
      mimeType: String(part.mediaType ?? "application/octet-stream"),
      ...(typeof part.filename === "string" ? { filename: part.filename } : {}),
    } as ThreadContentPart;
  }
  if (type === "source-url") {
    return {
      type: "source",
      sourceType: "url",
      id: String(part.sourceId ?? ""),
      url: String(part.url ?? ""),
      ...(typeof part.title === "string" ? { title: part.title } : {}),
    } as ThreadContentPart;
  }
  if (type === "source-document") {
    return {
      type: "source",
      sourceType: "document",
      id: String(part.sourceId ?? ""),
      title: String(part.title ?? ""),
      mediaType: String(part.mediaType ?? "application/octet-stream"),
      ...(typeof part.filename === "string" ? { filename: part.filename } : {}),
    } as ThreadContentPart;
  }
  if (type.startsWith("data-")) {
    return { type, data: part.data } as ThreadContentPart;
  }
  return null;
}

function toMetadata(value: unknown): ThreadMessageLike["metadata"] | undefined {
  const record = asRecord(value);
  const custom = record ? asRecord(record.custom) : null;
  if (custom) {
    return { custom: custom as Record<string, unknown> };
  }
  return undefined;
}

export function uiMessageToThreadMessageLike(
  stored: StoredUiMessage,
): ThreadMessageLike {
  const { message, id } = stored;
  const parts = Array.isArray(message.parts) ? message.parts : [];
  const content: ThreadContentPart[] = [];
  for (const rawPart of parts) {
    const record = asRecord(rawPart);
    if (!record || typeof record.type !== "string") continue;
    const converted = toContentPart(record as PartRecord);
    if (converted) content.push(converted);
  }

  const metadata = toMetadata(message.metadata);

  return {
    role: message.role,
    id,
    content,
    ...(metadata ? { metadata } : {}),
  };
}

function generateId(): string {
  if (
    typeof crypto !== "undefined" &&
    typeof crypto.randomUUID === "function"
  ) {
    return crypto.randomUUID();
  }
  return `msg_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 10)}`;
}

export function uiRepositoryToExported(
  repository: StoredUiRepository,
): ExportedMessageRepository {
  const idRemap = new Map<string, string>();
  const resolved = repository.messages.map((stored) => {
    const rawId = typeof stored.id === "string" ? stored.id : "";
    let id = rawId;
    if (id.length === 0) {
      id = generateId();
      idRemap.set(rawId, id);
    }
    const message: UIMessage =
      id === stored.message.id ? stored.message : { ...stored.message, id };
    return { id, parentId: stored.parentId, message };
  });

  const remapId = (value: string | null): string | null =>
    value === null ? null : (idRemap.get(value) ?? value);

  const originalById = new Map(resolved.map((s) => [s.id, s.message]));
  const items = resolved.map((stored) => ({
    message: uiMessageToThreadMessageLike(stored),
    parentId: remapId(stored.parentId),
  }));
  const exported = ExportedMessageRepository.fromBranchableArray(items, {
    headId: remapId(repository.headId),
  });
  for (const item of exported.messages) {
    const original = originalById.get(item.message.id);
    if (original) {
      bindExternalStoreMessage(item.message, [original]);
    }
  }
  return exported;
}
