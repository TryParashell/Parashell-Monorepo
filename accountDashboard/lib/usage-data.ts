import { sql } from "drizzle-orm";
import { getDb } from "@/lib/db";
import { getCreditMarkup } from "@/lib/pricing-markup";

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
  const creditMarkup = getCreditMarkup().toString();

  const rows = (await db.execute(sql`
    SELECT
      to_char(
        date_trunc('day', cu.created_at AT TIME ZONE 'UTC'),
        'YYYY-MM-DD'
      ) AS date,
      COALESCE(SUM(cu.input_tokens), 0)::bigint AS input_tokens,
      COALESCE(SUM(cu.output_tokens), 0)::bigint AS output_tokens,
      COUNT(*)::bigint AS requests,
      COALESCE(
        SUM(TRUNC(cu.cost_usd * ${creditMarkup}::numeric, 6)),
        0
      ) AS cost
    FROM completion_usage cu
    JOIN chats c ON c.id = cu.chat_id
    WHERE c.user_id = ${userId}
      AND cu.is_deleted = false
      AND cu.created_at >= ${fromIso}
      AND cu.created_at <= ${toIso}
    GROUP BY 1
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
