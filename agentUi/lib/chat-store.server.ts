import "server-only";
import type { ExportedMessageRepository } from "@assistant-ui/react";

import { getSql } from "@/lib/db";
import type {
  ChatSession,
  ChatSessionInput,
  ChatSessionPatch,
} from "@/lib/chat-types";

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

type CompletionRow = {
  id: string;
  parent_id: string | null;
  role: string;
  payload: {
    message: ExportedMessageRepository["messages"][number]["message"];
    runConfig?: ExportedMessageRepository["messages"][number]["runConfig"];
  };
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
  await sql`
    DELETE FROM "chats" WHERE "id" = ${id} AND "user_id" = ${userId}
  `;
}

export async function getMessages(
  userId: string,
  id: string,
): Promise<ExportedMessageRepository | null> {
  const sql = await getSql();
  const chatRows = await sql<{ head_id: string | null }[]>`
    SELECT "head_id" FROM "chats"
    WHERE "id" = ${id} AND "user_id" = ${userId}
  `;
  if (chatRows.length === 0) {
    return null;
  }

  const rows = await sql<CompletionRow[]>`
    SELECT "id", "parent_id", "role", "payload"
    FROM "chat_completions"
    WHERE "chat_id" = ${id}
    ORDER BY "position" ASC
  `;

  return {
    headId: chatRows[0].head_id,
    messages: rows.map((row) => ({
      message: row.payload.message,
      parentId: row.parent_id,
      ...(row.payload.runConfig ? { runConfig: row.payload.runConfig } : {}),
    })),
  };
}

export async function saveMessages(
  userId: string,
  id: string,
  repository: ExportedMessageRepository,
): Promise<boolean> {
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

    await tx`DELETE FROM "chat_completions" WHERE "chat_id" = ${id}`;

    let position = 0;
    for (const item of repository.messages) {
      const role =
        typeof item.message.role === "string" ? item.message.role : "assistant";
      const payload = tx.json({
        message: item.message,
        ...(item.runConfig ? { runConfig: item.runConfig } : {}),
      } as unknown as Parameters<typeof tx.json>[0]);
      await tx`
        INSERT INTO "chat_completions"
          ("chat_id", "id", "parent_id", "position", "role", "payload")
        VALUES (
          ${id},
          ${item.message.id},
          ${item.parentId},
          ${position},
          ${role},
          ${payload}
        )
      `;
      position += 1;
    }

    await tx`
      UPDATE "chats" SET
        "head_id" = ${repository.headId ?? null},
        "updated_at" = now()
      WHERE "id" = ${id}
    `;

    return true;
  });
}
