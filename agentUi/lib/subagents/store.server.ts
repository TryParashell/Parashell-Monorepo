import "server-only";
import { randomUUID } from "node:crypto";
import type { UIMessage } from "ai";

import { getSql } from "@/lib/db";
import type { ReasoningEffortChoice } from "@/lib/model-store";
import {
  MAX_SUBAGENT_DEPTH,
  SUBAGENT_STATUSES,
  isTerminalStatus,
  type StoredSubagentMessage,
  type SubagentMessageInput,
  type SubagentPatch,
  type SubagentRecord,
  type SubagentSpawnInput,
  type SubagentStatus,
  type SubagentTranscript,
} from "@/lib/subagents/types";

type SubagentRow = {
  id: string;
  chat_id: string;
  parent_subagent_id: string | null;
  depth: number;
  label: string;
  system_prompt: string;
  user_prompt: string;
  model_id: string;
  reasoning_effort: string;
  status: string;
  summary: string | null;
  error: string | null;
  created_at: Date;
  updated_at: Date;
};

type SubagentMessageRow = {
  id: string;
  parent_id: string | null;
  payload: UIMessage;
};

const PENDING_INJECTION_POSITION = -1;

const INJECTION_PREFIX = "[Context injected by the parent agent]";

const VALID_EFFORTS: ReasoningEffortChoice[] = [
  "off",
  "minimal",
  "low",
  "medium",
  "high",
  "xhigh",
  "max",
];

function normalizeEffort(value: string): ReasoningEffortChoice {
  return VALID_EFFORTS.includes(value as ReasoningEffortChoice)
    ? (value as ReasoningEffortChoice)
    : "medium";
}

function normalizeStatus(value: string): SubagentStatus {
  return SUBAGENT_STATUSES.includes(value as SubagentStatus)
    ? (value as SubagentStatus)
    : "pending";
}

function toRecord(row: SubagentRow): SubagentRecord {
  return {
    id: row.id,
    chatId: row.chat_id,
    parentSubagentId: row.parent_subagent_id,
    depth: row.depth,
    label: row.label,
    systemPrompt: row.system_prompt,
    userPrompt: row.user_prompt,
    modelId: row.model_id,
    reasoningEffort: normalizeEffort(row.reasoning_effort),
    status: normalizeStatus(row.status),
    summary: row.summary,
    error: row.error,
    createdAt: row.created_at.getTime(),
    updatedAt: row.updated_at.getTime(),
  };
}

async function chatIsOwned(userId: string, chatId: string): Promise<boolean> {
  const sql = await getSql();
  const rows = await sql<{ id: string }[]>`
    SELECT "id" FROM "chats" WHERE "id" = ${chatId} AND "user_id" = ${userId}
  `;
  return rows.length > 0;
}

export async function listSubagents(
  userId: string,
  chatId: string,
): Promise<SubagentRecord[]> {
  const sql = await getSql();
  const rows = await sql<SubagentRow[]>`
    SELECT * FROM "subagents"
    WHERE "chat_id" = ${chatId} AND "user_id" = ${userId}
    ORDER BY "created_at" ASC
  `;
  return rows.map(toRecord);
}

export async function getSubagent(
  userId: string,
  id: string,
): Promise<SubagentRecord | null> {
  const sql = await getSql();
  const rows = await sql<SubagentRow[]>`
    SELECT * FROM "subagents"
    WHERE "id" = ${id} AND "user_id" = ${userId}
  `;
  return rows[0] ? toRecord(rows[0]) : null;
}

export type SpawnResult =
  { ok: true; subagent: SubagentRecord } | { ok: false; error: string };

export async function spawnSubagent(
  userId: string,
  input: SubagentSpawnInput,
): Promise<SpawnResult> {
  if (input.depth < 1 || input.depth > MAX_SUBAGENT_DEPTH) {
    return {
      ok: false,
      error: `Subagent depth ${input.depth} is out of range. The parent runs at depth 0 and subagents may nest only to depth ${MAX_SUBAGENT_DEPTH}.`,
    };
  }

  if (!(await chatIsOwned(userId, input.chatId))) {
    return { ok: false, error: "You do not have access to this chat." };
  }

  const sql = await getSql();

  if (input.parentSubagentId) {
    const parent = await getSubagent(userId, input.parentSubagentId);
    if (!parent) {
      return { ok: false, error: "The parent subagent was not found." };
    }
    if (parent.chatId !== input.chatId) {
      return {
        ok: false,
        error: "The parent subagent belongs to a different chat.",
      };
    }
    if (parent.depth + 1 !== input.depth) {
      return {
        ok: false,
        error: "The subagent depth does not follow its parent's depth.",
      };
    }
    if (parent.depth >= MAX_SUBAGENT_DEPTH) {
      return {
        ok: false,
        error: `Subagents cannot be nested deeper than depth ${MAX_SUBAGENT_DEPTH}.`,
      };
    }
  }

  const rows = await sql<SubagentRow[]>`
    INSERT INTO "subagents"
      ("id", "chat_id", "user_id", "parent_subagent_id", "depth", "label",
       "system_prompt", "user_prompt", "model_id", "reasoning_effort", "status")
    VALUES (
      ${input.id}, ${input.chatId}, ${userId}, ${input.parentSubagentId},
      ${input.depth}, ${input.label}, ${input.systemPrompt}, ${input.userPrompt},
      ${input.modelId}, ${input.reasoningEffort}, 'pending'
    )
    ON CONFLICT ("id") DO NOTHING
    RETURNING *
  `;

  if (!rows[0]) {
    const existing = await getSubagent(userId, input.id);
    if (existing) {
      return { ok: true, subagent: existing };
    }
    return { ok: false, error: "Failed to create the subagent." };
  }

  return { ok: true, subagent: toRecord(rows[0]) };
}

export async function updateSubagent(
  userId: string,
  id: string,
  patch: SubagentPatch,
): Promise<SubagentRecord | null> {
  const sql = await getSql();
  const status = patch.status ?? null;
  const rows = await sql<SubagentRow[]>`
    UPDATE "subagents" SET
      "status" = COALESCE(${status}, "status"),
      "summary" = CASE WHEN ${patch.summary !== undefined} THEN ${patch.summary ?? null} ELSE "summary" END,
      "error" = CASE WHEN ${patch.error !== undefined} THEN ${patch.error ?? null} ELSE "error" END,
      "label" = COALESCE(${patch.label ?? null}, "label"),
      "updated_at" = now()
    WHERE "id" = ${id} AND "user_id" = ${userId}
    RETURNING *
  `;
  return rows[0] ? toRecord(rows[0]) : null;
}

export type KillResult = {
  root: SubagentRecord | null;
  affected: SubagentRecord[];
};

export async function killSubagent(
  userId: string,
  id: string,
): Promise<KillResult> {
  const [sql, descendants] = await Promise.all([
    getSql(),
    collectDescendantIds(userId, id),
  ]);
  const ids = [id, ...descendants];
  const rows = await sql<SubagentRow[]>`
    UPDATE "subagents" SET
      "status" = 'killed',
      "updated_at" = now()
    WHERE "id" = ANY(${ids}) AND "user_id" = ${userId}
      AND "status" NOT IN ('completed', 'failed')
    RETURNING *
  `;
  const affected = rows.map(toRecord);
  const target = affected.find((record) => record.id === id);
  if (target) {
    return { root: target, affected };
  }
  const root = await getSubagent(userId, id);
  return { root, affected: root ? [...affected, root] : affected };
}

async function collectDescendantIds(
  userId: string,
  id: string,
): Promise<string[]> {
  const sql = await getSql();
  const rows = await sql<{ id: string; parent_subagent_id: string | null }[]>`
    SELECT "id", "parent_subagent_id" FROM "subagents"
    WHERE "user_id" = ${userId}
  `;
  const childrenByParent = new Map<string, string[]>();
  for (const row of rows) {
    if (!row.parent_subagent_id) continue;
    const list = childrenByParent.get(row.parent_subagent_id) ?? [];
    list.push(row.id);
    childrenByParent.set(row.parent_subagent_id, list);
  }
  const result: string[] = [];
  const queue = [...(childrenByParent.get(id) ?? [])];
  while (queue.length > 0) {
    const current = queue.shift() as string;
    result.push(current);
    queue.push(...(childrenByParent.get(current) ?? []));
  }
  return result;
}

export async function getSubagentTranscript(
  userId: string,
  id: string,
): Promise<SubagentTranscript | null> {
  const sql = await getSql();
  const owned = await sql<{ head_id: string | null }[]>`
    SELECT "head_id" FROM "subagents"
    WHERE "id" = ${id} AND "user_id" = ${userId}
  `;
  if (owned.length === 0) {
    return null;
  }
  const rows = await sql<SubagentMessageRow[]>`
    SELECT "id", "parent_id", "payload"
    FROM "subagent_messages"
    WHERE "subagent_id" = ${id} AND "position" >= 0
    ORDER BY "position" ASC
  `;
  return {
    headId: owned[0].head_id,
    messages: rows.map((row) => ({
      id: row.id,
      parentId: row.parent_id,
      message: row.payload,
    })) as StoredSubagentMessage[],
  };
}

export async function getBranchTranscript(
  userId: string,
  id: string,
  parentId: string | null,
): Promise<UIMessage[]> {
  if (!parentId) return [];
  const sql = await getSql();
  const owned = await sql<{ id: string }[]>`
    SELECT "id" FROM "subagents"
    WHERE "id" = ${id} AND "user_id" = ${userId}
  `;
  if (owned.length === 0) return [];

  const rows = await sql<SubagentMessageRow[]>`
    SELECT "id", "parent_id", "payload"
    FROM "subagent_messages"
    WHERE "subagent_id" = ${id} AND "position" >= 0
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

export async function saveSubagentMessages(
  userId: string,
  id: string,
  items: SubagentMessageInput[],
): Promise<boolean> {
  if (items.length === 0) return true;
  const sql = await getSql();
  return sql.begin(async (tx) => {
    const owned = await tx<{ id: string }[]>`
      SELECT "id" FROM "subagents"
      WHERE "id" = ${id} AND "user_id" = ${userId}
      FOR UPDATE
    `;
    if (owned.length === 0) {
      return false;
    }

    const maxRows = await tx<{ max: number | null }[]>`
      SELECT MAX("position") AS max FROM "subagent_messages"
      WHERE "subagent_id" = ${id}
    `;
    let position = (maxRows[0]?.max ?? -1) + 1;
    let headId: string | null = null;

    for (const item of items) {
      const providedId = item.message.id;
      const messageId =
        typeof providedId === "string" && providedId.length > 0
          ? providedId
          : randomUUID();
      const message =
        messageId === providedId
          ? item.message
          : { ...item.message, id: messageId };
      const payload = tx.json(
        message as unknown as Parameters<typeof tx.json>[0],
      );
      await tx`
        INSERT INTO "subagent_messages"
          ("subagent_id", "id", "parent_id", "position", "role", "payload")
        VALUES (
          ${id}, ${messageId}, ${item.parentId}, ${position},
          ${message.role}, ${payload}
        )
        ON CONFLICT ("subagent_id", "id") DO UPDATE SET
          "parent_id" = EXCLUDED."parent_id",
          "role" = EXCLUDED."role",
          "payload" = EXCLUDED."payload"
      `;
      headId = messageId;
      position += 1;
    }

    await tx`
      UPDATE "subagents" SET "head_id" = ${headId}, "updated_at" = now()
      WHERE "id" = ${id}
    `;
    return true;
  });
}

export async function addInjectedMessage(
  userId: string,
  subagentId: string,
  content: string,
): Promise<StoredSubagentMessage | null> {
  const sql = await getSql();
  return sql.begin(async (tx) => {
    const owned = await tx<{ status: string }[]>`
      SELECT "status" FROM "subagents"
      WHERE "id" = ${subagentId} AND "user_id" = ${userId}
      FOR UPDATE
    `;
    if (owned.length === 0) {
      return null;
    }
    if (isTerminalStatus(normalizeStatus(owned[0].status))) {
      return null;
    }

    const message: UIMessage = {
      id: randomUUID(),
      role: "user",
      parts: [{ type: "text", text: `${INJECTION_PREFIX}\n${content}` }],
    };
    const payload = tx.json(
      message as unknown as Parameters<typeof tx.json>[0],
    );
    await tx`
      INSERT INTO "subagent_messages"
        ("subagent_id", "id", "parent_id", "position", "role", "payload")
      VALUES (
        ${subagentId}, ${message.id}, NULL,
        ${PENDING_INJECTION_POSITION}, ${message.role}, ${payload}
      )
    `;
    return { id: message.id, parentId: null, message };
  });
}

export async function attachInjectedMessages(
  userId: string,
  subagentId: string,
  parentId: string | null,
): Promise<UIMessage[]> {
  const sql = await getSql();
  return sql.begin(async (tx) => {
    const owned = await tx<{ id: string }[]>`
      SELECT "id" FROM "subagents"
      WHERE "id" = ${subagentId} AND "user_id" = ${userId}
      FOR UPDATE
    `;
    if (owned.length === 0) {
      return [];
    }

    const pending = await tx<{ id: string; payload: UIMessage }[]>`
      SELECT "id", "payload" FROM "subagent_messages"
      WHERE "subagent_id" = ${subagentId}
        AND "parent_id" IS NULL
        AND "position" = ${PENDING_INJECTION_POSITION}
      ORDER BY "created_at" ASC, "id" ASC
    `;
    if (pending.length === 0) {
      return [];
    }

    const maxRows = await tx<{ max: number | null }[]>`
      SELECT MAX("position") AS max FROM "subagent_messages"
      WHERE "subagent_id" = ${subagentId} AND "position" >= 0
    `;
    let position = (maxRows[0]?.max ?? -1) + 1;
    let cursor: string | null = parentId;
    const attached: UIMessage[] = [];

    for (const row of pending) {
      await tx`
        UPDATE "subagent_messages"
        SET "parent_id" = ${cursor}, "position" = ${position}
        WHERE "subagent_id" = ${subagentId} AND "id" = ${row.id}
          AND "position" = ${PENDING_INJECTION_POSITION}
      `;
      attached.push(row.payload);
      cursor = row.id;
      position += 1;
    }

    await tx`
      UPDATE "subagents" SET "head_id" = ${cursor}, "updated_at" = now()
      WHERE "id" = ${subagentId}
    `;
    return attached;
  });
}
