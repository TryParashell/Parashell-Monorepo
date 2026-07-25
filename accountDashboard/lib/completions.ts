import { sql } from "drizzle-orm";
import { getDb } from "@/lib/db";
import { applyCreditMarkupUsd, getCreditMarkup } from "@/lib/pricing-markup";

export type CompletionsView = "completions" | "chats";

export const DEFAULT_PAGE_SIZE = 50;
export const MAX_PAGE_SIZE = 100;
export const PAGE_SIZE_OPTIONS = [10, 25, 50, 100] as const;

export type CompletionRow = {
  id: string;
  chatId: string;
  type: string;
  createdAt: string;
  model: string | null;
  inputTokens: number | null;
  outputTokens: number | null;
  costUsd: number | null;
};

export type ChatRow = {
  chatId: string;
  createdAt: string;
  model: string | null;
  completions: number;
  inputTokens: number;
  outputTokens: number;
  costUsd: number;
};

export type CompletionsPage<T> = {
  view: CompletionsView;
  rows: T[];
  total: number;
  page: number;
  pageSize: number;
  pageCount: number;
};

export function normalizeView(value: string | null): CompletionsView {
  return value === "chats" ? "chats" : "completions";
}

export function normalizePageSize(value: string | null): number {
  const parsed = Number.parseInt(value ?? "", 10);
  if (!Number.isFinite(parsed) || parsed <= 0) {
    return DEFAULT_PAGE_SIZE;
  }
  return Math.min(parsed, MAX_PAGE_SIZE);
}

export function normalizePage(value: string | null): number {
  const parsed = Number.parseInt(value ?? "", 10);
  if (!Number.isFinite(parsed) || parsed <= 0) {
    return 1;
  }
  return parsed;
}

function toNumber(value: unknown): number {
  if (typeof value === "number") {
    return value;
  }
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : 0;
}

function toNullableNumber(value: unknown): number | null {
  if (value === null || value === undefined) {
    return null;
  }
  return toNumber(value);
}

function toIsoString(value: unknown): string {
  if (value instanceof Date) {
    return value.toISOString();
  }
  return new Date(String(value)).toISOString();
}

function toBilledCost(value: unknown, creditMarkup: number): number | null {
  const rawUsd = toNullableNumber(value);
  if (rawUsd === null) {
    return null;
  }
  return applyCreditMarkupUsd({ rawUsd, creditMarkup });
}

async function countCompletions(userId: string): Promise<number> {
  const db = await getDb();
  const rows = (await db.execute(sql`
    SELECT COUNT(*)::bigint AS total
    FROM chat_completions cc
    JOIN chats c ON c.id = cc.chat_id
    WHERE c.user_id = ${userId} AND cc.is_deleted = false AND cc.role <> 'user'
  `)) as Array<{ total: unknown }>;
  return toNumber(rows[0]?.total);
}

async function countChats(userId: string): Promise<number> {
  const db = await getDb();
  const rows = (await db.execute(sql`
    SELECT COUNT(DISTINCT cu.chat_id)::bigint AS total
    FROM completion_usage cu
    JOIN chats c ON c.id = cu.chat_id
    WHERE c.user_id = ${userId} AND cu.is_deleted = false
  `)) as Array<{ total: unknown }>;
  return toNumber(rows[0]?.total);
}

export async function getCompletionsPage(
  userId: string,
  page: number,
  pageSize: number,
): Promise<CompletionsPage<CompletionRow>> {
  const db = await getDb();
  const creditMarkup = getCreditMarkup();
  const total = await countCompletions(userId);
  const pageCount = Math.max(1, Math.ceil(total / pageSize));
  const currentPage = Math.min(page, pageCount);
  const offset = (currentPage - 1) * pageSize;

  const rows = (await db.execute(sql`
    WITH RECURSIVE base AS (
      SELECT
        cc.chat_id,
        cc.id,
        cc.parent_id,
        cc.role,
        cc.created_at,
        cu.model_id AS own_model,
        cu.input_tokens,
        cu.output_tokens,
        cu.cost_usd
      FROM chat_completions cc
      JOIN chats c ON c.id = cc.chat_id
      LEFT JOIN completion_usage cu
        ON cu.chat_id = cc.chat_id
        AND cu.message_id = cc.id
        AND cu.is_deleted = false
      WHERE c.user_id = ${userId} AND cc.is_deleted = false
    ),
    resolved AS (
      SELECT b.chat_id, b.id, b.own_model AS model
      FROM base b
      WHERE b.parent_id IS NULL
        OR NOT EXISTS (
          SELECT 1 FROM base p
          WHERE p.chat_id = b.chat_id AND p.id = b.parent_id
        )
      UNION ALL
      SELECT child.chat_id, child.id, COALESCE(child.own_model, r.model)
      FROM base child
      JOIN resolved r
        ON r.chat_id = child.chat_id AND r.id = child.parent_id
    )
    SELECT
      b.id AS id,
      b.chat_id AS chat_id,
      b.role AS type,
      b.created_at AS created_at,
      COALESCE(r.model, b.own_model) AS model,
      b.input_tokens AS input_tokens,
      b.output_tokens AS output_tokens,
      b.cost_usd AS cost_usd
    FROM base b
    LEFT JOIN resolved r ON r.chat_id = b.chat_id AND r.id = b.id
    WHERE b.role <> 'user'
    ORDER BY b.created_at DESC, b.chat_id, b.id
    LIMIT ${pageSize} OFFSET ${offset}
  `)) as Array<Record<string, unknown>>;

  return {
    view: "completions",
    rows: rows.map((row) => ({
      id: String(row.id),
      chatId: String(row.chat_id),
      type: String(row.type),
      createdAt: toIsoString(row.created_at),
      model:
        row.model === null || row.model === undefined
          ? null
          : String(row.model),
      inputTokens: toNullableNumber(row.input_tokens),
      outputTokens: toNullableNumber(row.output_tokens),
      costUsd: toBilledCost(row.cost_usd, creditMarkup),
    })),
    total,
    page: currentPage,
    pageSize,
    pageCount,
  };
}

export async function getChatsPage(
  userId: string,
  page: number,
  pageSize: number,
): Promise<CompletionsPage<ChatRow>> {
  const db = await getDb();
  const creditMarkup = getCreditMarkup().toString();
  const total = await countChats(userId);
  const pageCount = Math.max(1, Math.ceil(total / pageSize));
  const currentPage = Math.min(page, pageCount);
  const offset = (currentPage - 1) * pageSize;

  const rows = (await db.execute(sql`
    SELECT
      cu.chat_id AS chat_id,
      MAX(cu.created_at) AS created_at,
      MODE() WITHIN GROUP (ORDER BY cu.model_id) AS model,
      COUNT(*)::bigint AS completions,
      COALESCE(SUM(cu.input_tokens), 0)::bigint AS input_tokens,
      COALESCE(SUM(cu.output_tokens), 0)::bigint AS output_tokens,
      COALESCE(
        SUM(TRUNC(cu.cost_usd * ${creditMarkup}::numeric, 6)),
        0
      ) AS cost_usd
    FROM completion_usage cu
    JOIN chats c ON c.id = cu.chat_id
    WHERE c.user_id = ${userId} AND cu.is_deleted = false
    GROUP BY cu.chat_id
    ORDER BY MAX(cu.created_at) DESC, cu.chat_id
    LIMIT ${pageSize} OFFSET ${offset}
  `)) as Array<Record<string, unknown>>;

  return {
    view: "chats",
    rows: rows.map((row) => ({
      chatId: String(row.chat_id),
      createdAt: toIsoString(row.created_at),
      model:
        row.model === null || row.model === undefined
          ? null
          : String(row.model),
      completions: toNumber(row.completions),
      inputTokens: toNumber(row.input_tokens),
      outputTokens: toNumber(row.output_tokens),
      costUsd: toNumber(row.cost_usd),
    })),
    total,
    page: currentPage,
    pageSize,
    pageCount,
  };
}
