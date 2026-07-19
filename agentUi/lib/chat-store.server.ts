import "server-only";
import { randomUUID } from "node:crypto";
import type { UIMessage } from "ai";

import { getSql } from "@/lib/db";
import type {
  ChatSession,
  ChatSessionInput,
  ChatSessionPatch,
} from "@/lib/chat-types";

const DEFAULT_CHAT_NAME = "New chat";
const DEFAULT_CHAT_ICON = "Chat";

export type UiMessageInput = {
  message: UIMessage;
  parentId: string | null;
};

export type StoredUiMessage = {
  id: string;
  parentId: string | null;
  message: UIMessage;
};

export type StoredUiRepository = {
  headId: string | null;
  messages: StoredUiMessage[];
};

type UiMessageRow = {
  id: string;
  parent_id: string | null;
  payload: UIMessage;
};

type ChatRow = {
  id: string;
  name: string;
  icon: string;
  starred: boolean;
  archived: boolean;
  head_id: string | null;
  created_at: Date;
  updated_at: Date;
};

function toSession(row: ChatRow): ChatSession {
  return {
    id: row.id,
    name: row.name,
    icon: row.icon,
    starred: row.starred,
    archived: row.archived,
    createdAt: row.created_at.getTime(),
    updatedAt: row.updated_at.getTime(),
  };
}

export async function listChats(userId: string): Promise<ChatSession[]> {
  const sql = await getSql();
  const rows = await sql<ChatRow[]>`
    SELECT "id", "name", "icon", "starred", "archived", "head_id",
           "created_at", "updated_at"
    FROM "chats"
    WHERE "user_id" = ${userId}
    ORDER BY "updated_at" DESC
  `;
  return rows.map(toSession);
}

export async function upsertChat(
  userId: string,
  input: ChatSessionInput,
): Promise<ChatSession> {
  const sql = await getSql();
  const rows = await sql<ChatRow[]>`
    INSERT INTO "chats" ("id", "user_id", "name", "icon", "starred", "archived")
    VALUES (
      ${input.id},
      ${userId},
      ${input.name},
      ${input.icon},
      ${input.starred ?? false},
      ${input.archived ?? false}
    )
    ON CONFLICT ("id") DO UPDATE SET
      "name" = EXCLUDED."name",
      "icon" = EXCLUDED."icon",
      "starred" = EXCLUDED."starred",
      "archived" = EXCLUDED."archived",
      "updated_at" = now()
    WHERE "chats"."user_id" = ${userId}
    RETURNING "id", "name", "icon", "starred", "archived", "head_id",
              "created_at", "updated_at"
  `;
  const row = rows[0];
  if (!row) {
    throw new Error("Chat is owned by another user.");
  }
  return toSession(row);
}

export async function updateChat(
  userId: string,
  id: string,
  patch: ChatSessionPatch,
): Promise<ChatSession | null> {
  const sql = await getSql();
  const updated = await sql<ChatRow[]>`
    UPDATE "chats" SET
      "name" = COALESCE(${patch.name ?? null}, "name"),
      "icon" = COALESCE(${patch.icon ?? null}, "icon"),
      "starred" = COALESCE(${patch.starred ?? null}, "starred"),
      "archived" = COALESCE(${patch.archived ?? null}, "archived"),
      "updated_at" = now()
    WHERE "id" = ${id} AND "user_id" = ${userId}
    RETURNING "id", "name", "icon", "starred", "archived", "head_id",
              "created_at", "updated_at"
  `;
  return updated[0] ? toSession(updated[0]) : null;
}

export async function deleteChat(userId: string, id: string): Promise<void> {
  const sql = await getSql();
  await sql.begin(async (tx) => {
    const owned = await tx<{ id: string }[]>`
      SELECT "id" FROM "chats"
      WHERE "id" = ${id} AND "user_id" = ${userId}
      FOR UPDATE
    `;
    if (owned.length === 0) {
      return;
    }
    await tx`
      UPDATE "chat_completions" SET "is_deleted" = true WHERE "chat_id" = ${id}
    `;
    await tx`
      UPDATE "completion_usage" SET "is_deleted" = true WHERE "chat_id" = ${id}
    `;
    await tx`
      DELETE FROM "chats" WHERE "id" = ${id} AND "user_id" = ${userId}
    `;
  });
}

export async function getMessages(
  userId: string,
  id: string,
): Promise<StoredUiRepository | null> {
  const sql = await getSql();
  const chatRows = await sql<{ head_id: string | null }[]>`
    SELECT "head_id" FROM "chats"
    WHERE "id" = ${id} AND "user_id" = ${userId}
  `;
  if (chatRows.length === 0) {
    return null;
  }

  const rows = await sql<UiMessageRow[]>`
    SELECT "id", "parent_id", "payload"
    FROM "chat_completions"
    WHERE "chat_id" = ${id} AND "is_deleted" = false
    ORDER BY "position" ASC
  `;

  return {
    headId: chatRows[0].head_id,
    messages: rows.map((row) => ({
      id: row.id,
      parentId: row.parent_id,
      message: row.payload,
    })),
  };
}

export async function ensureChat(userId: string, id: string): Promise<boolean> {
  const sql = await getSql();
  await sql`
    INSERT INTO "chats" ("id", "user_id", "name", "icon")
    VALUES (${id}, ${userId}, ${DEFAULT_CHAT_NAME}, ${DEFAULT_CHAT_ICON})
    ON CONFLICT ("id") DO NOTHING
  `;
  const rows = await sql<{ user_id: string }[]>`
    SELECT "user_id" FROM "chats" WHERE "id" = ${id}
  `;
  return rows.length > 0 && rows[0].user_id === userId;
}

export async function getBranchUiMessages(
  userId: string,
  id: string,
  parentId: string | null,
): Promise<UIMessage[]> {
  if (!parentId) return [];
  const sql = await getSql();
  const owned = await sql<{ id: string }[]>`
    SELECT "id" FROM "chats" WHERE "id" = ${id} AND "user_id" = ${userId}
  `;
  if (owned.length === 0) return [];

  const rows = await sql<UiMessageRow[]>`
    SELECT "id", "parent_id", "payload"
    FROM "chat_completions"
    WHERE "chat_id" = ${id} AND "is_deleted" = false
  `;
  const byId = new Map(rows.map((row) => [row.id, row]));

  const chain: UIMessage[] = [];
  const seen = new Set<string>();
  let cursor: string | null = parentId;
  while (cursor !== null && !seen.has(cursor)) {
    const row = byId.get(cursor);
    if (!row) break;
    seen.add(cursor);
    chain.push(row.payload);
    cursor = row.parent_id;
  }
  chain.reverse();
  return chain;
}

export async function saveUiMessages(
  userId: string,
  id: string,
  items: UiMessageInput[],
): Promise<boolean> {
  if (items.length === 0) return true;
  const sql = await getSql();
  return sql.begin(async (tx) => {
    const owned = await tx<{ id: string }[]>`
      SELECT "id" FROM "chats"
      WHERE "id" = ${id} AND "user_id" = ${userId}
      FOR UPDATE
    `;
    if (owned.length === 0) {
      return false;
    }

    const maxRows = await tx<{ max: number | null }[]>`
      SELECT MAX("position") AS max FROM "chat_completions" WHERE "chat_id" = ${id}
    `;
    let position = (maxRows[0]?.max ?? -1) + 1;

    let headId: string | null = null;
    for (const item of items) {
      const messageId =
        typeof item.message.id === "string" && item.message.id.length > 0
          ? item.message.id
          : randomUUID();
      const message =
        messageId === item.message.id
          ? item.message
          : { ...item.message, id: messageId };
      const payload = tx.json(
        message as unknown as Parameters<typeof tx.json>[0],
      );
      await tx`
        INSERT INTO "chat_completions"
          ("chat_id", "id", "parent_id", "position", "role", "payload")
        VALUES (
          ${id},
          ${messageId},
          ${item.parentId},
          ${position},
          ${message.role},
          ${payload}
        )
        ON CONFLICT ("chat_id", "id") DO UPDATE SET
          "parent_id" = EXCLUDED."parent_id",
          "role" = EXCLUDED."role",
          "payload" = EXCLUDED."payload"
      `;
      headId = messageId;
      position += 1;
    }

    await tx`
      UPDATE "chats" SET "head_id" = ${headId}, "updated_at" = now()
      WHERE "id" = ${id}
    `;

    return true;
  });
}

export async function updateUiMessageClientTiming(
  userId: string,
  chatId: string,
  messageId: string,
  timingId: string,
  clientTotalMs: number,
): Promise<boolean> {
  const sql = await getSql();
  const rows = await sql<{ id: string }[]>`
    UPDATE "chat_completions" AS completion
    SET "payload" = jsonb_set(
      completion."payload",
      '{metadata,custom,clientTotalMs}',
      to_jsonb(${clientTotalMs}::double precision),
      true
    )
    WHERE completion."chat_id" = ${chatId}
      AND completion."id" = ${messageId}
      AND completion."role" = 'assistant'
      AND completion."is_deleted" = false
      AND completion."payload" #>> '{metadata,custom,timingId}' = ${timingId}
      AND EXISTS (
        SELECT 1 FROM "chats"
        WHERE "id" = ${chatId} AND "user_id" = ${userId}
      )
    RETURNING completion."id"
  `;
  return rows.length > 0;
}

export type CompletionUsageRecord = {
  messageId: string;
  parentId: string | null;
  modelId: string;
  inputTokens: number;
  outputTokens: number;
  totalTokens: number;
  reasoningTokens: number | null;
  cachedInputTokens: number | null;
  costUsd: number;
  text: string;
};

export async function recordCompletionUsage(
  userId: string,
  chatId: string,
  record: CompletionUsageRecord,
): Promise<void> {
  const sql = await getSql();
  await sql`
    INSERT INTO "completion_usage"
      ("chat_id", "message_id", "user_id", "parent_id", "model_id",
       "input_tokens", "output_tokens", "total_tokens", "reasoning_tokens",
       "cached_input_tokens", "cost_usd", "text")
    SELECT ${chatId}, ${record.messageId}, ${userId}, ${record.parentId},
           ${record.modelId}, ${record.inputTokens}, ${record.outputTokens},
           ${record.totalTokens}, ${record.reasoningTokens},
           ${record.cachedInputTokens}, ${record.costUsd}, ${record.text}
    WHERE EXISTS (
      SELECT 1 FROM "chats"
      WHERE "id" = ${chatId} AND "user_id" = ${userId}
    )
    ON CONFLICT ("chat_id", "message_id") DO NOTHING
  `;
}

export function toUiBranchInputs(messages: UIMessage[]): UiMessageInput[] {
  return messages.map((message, index) => ({
    message,
    parentId: index > 0 ? messages[index - 1].id : null,
  }));
}
