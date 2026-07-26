import { sql } from "drizzle-orm";
import { getDb } from "@/lib/db";
import { getUserByWorkosId } from "@/lib/user";

export type DailyUsage = {
  date: string;
  inputTokens: number;
  outputTokens: number;
  traces: number;
  observations: number;
  cost: number;
};

export type UserUsage = {
  daily: DailyUsage[];
};

function toNumber(value: unknown): number {
  if (typeof value === "number") {
    return value;
  }
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : 0;
}

export async function fetchUserUsage(
  userId: string,
  fromIso: string,
  toIso: string,
): Promise<UserUsage> {
  const db = await getDb();
  const dbUser = await getUserByWorkosId(userId);
  const stripeCustomerId = dbUser?.stripeCustomerId ?? "";

  const rows = (await db.execute(sql`
    WITH tokens AS (
      SELECT
        to_char(
          date_trunc('day', cc.created_at AT TIME ZONE 'UTC'),
          'YYYY-MM-DD'
        ) AS date,
        COALESCE(SUM(cc.input_tokens), 0)::bigint AS input_tokens,
        COALESCE(SUM(cc.output_tokens), 0)::bigint AS output_tokens,
        COUNT(*)::bigint AS requests
      FROM chat_completions cc
      JOIN chats c ON c.id = cc.chat_id
      WHERE c.user_id = ${userId}
        AND cc.is_deleted = false
        AND cc.role <> 'user'
        AND cc.created_at >= ${fromIso}
        AND cc.created_at <= ${toIso}
      GROUP BY 1
    ),
    costs AS (
      SELECT
        to_char(
          date_trunc('day', cl.created_at AT TIME ZONE 'UTC'),
          'YYYY-MM-DD'
        ) AS date,
        SUM(-cl.amount_micros)::numeric / 1000000 AS cost
      FROM credit_ledger cl
      WHERE cl.stripe_customer_id = ${stripeCustomerId}
        AND cl.entry_type = 'debit'
        AND cl.created_at >= ${fromIso}
        AND cl.created_at <= ${toIso}
      GROUP BY 1
    )
    SELECT
      COALESCE(t.date, k.date) AS date,
      COALESCE(t.input_tokens, 0) AS input_tokens,
      COALESCE(t.output_tokens, 0) AS output_tokens,
      COALESCE(t.requests, 0) AS requests,
      COALESCE(k.cost, 0) AS cost
    FROM tokens t
    FULL OUTER JOIN costs k ON k.date = t.date
    ORDER BY 1 ASC
  `)) as Array<Record<string, unknown>>;

  const daily = rows.map((row) => {
    const requests = toNumber(row.requests);
    return {
      date: String(row.date),
      inputTokens: toNumber(row.input_tokens),
      outputTokens: toNumber(row.output_tokens),
      traces: requests,
      observations: requests,
      cost: toNumber(row.cost),
    };
  });

  return { daily };
}
