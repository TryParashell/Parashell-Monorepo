import postgres from "postgres";
import { loadConfig } from "./config.js";

export type Sql = postgres.Sql<Record<string, never>>;

let sqlInstance: Sql | null = null;

export function getSql(): Sql {
  if (sqlInstance !== null) {
    return sqlInstance;
  }

  const config = loadConfig();
  const isLocal =
    config.databaseUrl.includes("localhost") ||
    config.databaseUrl.includes("127.0.0.1");

  sqlInstance = postgres(config.databaseUrl, {
    prepare: false,
    max: 1,
    idle_timeout: 20,
    connect_timeout: 10,
    ssl: isLocal ? false : "require",
  });

  return sqlInstance;
}

export async function closeSql(): Promise<void> {
  if (sqlInstance !== null) {
    await sqlInstance.end({ timeout: 5 });
    sqlInstance = null;
  }
}

export interface UserRecord {
  id: string;
  workos_id: string;
  email: string;
  stripe_customer_id: string | null;
}

export async function findUserByStripeCustomerId(
  stripeCustomerId: string
): Promise<UserRecord | null> {
  const sql = getSql();
  const rows = await sql<UserRecord[]>`
    SELECT id, workos_id, email, stripe_customer_id
    FROM users
    WHERE stripe_customer_id = ${stripeCustomerId}
    LIMIT 1
  `;
  return rows[0] ?? null;
}

export async function claimEvent(
  eventId: string,
  eventType: string
): Promise<boolean> {
  const sql = getSql();
  const rows = await sql`
    INSERT INTO processed_webhook_events (event_id, event_type, processed_at)
    VALUES (${eventId}, ${eventType}, now())
    ON CONFLICT (event_id) DO NOTHING
    RETURNING event_id
  `;
  return rows.length > 0;
}

export async function releaseEvent(eventId: string): Promise<void> {
  const sql = getSql();
  await sql`
    DELETE FROM processed_webhook_events
    WHERE event_id = ${eventId}
  `;
}
