import "server-only";
import postgres from "postgres";

type Sql = ReturnType<typeof postgres>;

let sqlInstance: Sql | null = null;
let schemaReady: Promise<void> | null = null;

function createClient(): Sql {
  const connectionString = process.env.DATABASE_URL;
  if (!connectionString) {
    throw new Error("DATABASE_URL is not set in the environment");
  }

  const isLocal =
    connectionString.includes("localhost") ||
    connectionString.includes("127.0.0.1");

  return postgres(connectionString, {
    prepare: false,
    connect_timeout: 10,
    idle_timeout: 20,
    max: 10,
    ssl: isLocal ? false : "require",
  });
}

function getClient(): Sql {
  if (!sqlInstance) {
    sqlInstance = createClient();
  }
  return sqlInstance;
}

async function ensureSchema(sql: Sql): Promise<void> {
  await sql`
    CREATE TABLE IF NOT EXISTS "chats" (
      "id" varchar(255) PRIMARY KEY,
      "user_id" varchar(255) NOT NULL,
      "name" varchar(255) NOT NULL,
      "icon" varchar(255) NOT NULL,
      "starred" boolean NOT NULL DEFAULT false,
      "archived" boolean NOT NULL DEFAULT false,
      "head_id" varchar(255),
      "created_at" timestamp with time zone NOT NULL DEFAULT now(),
      "updated_at" timestamp with time zone NOT NULL DEFAULT now()
    )
  `;
  await sql`
    CREATE INDEX IF NOT EXISTS "chats_user_id_updated_at_idx"
      ON "chats" ("user_id", "updated_at" DESC)
  `;
  await sql`
    DO $migrate_chat_store$
    BEGIN
      IF EXISTS (
        SELECT 1 FROM information_schema.tables
        WHERE table_schema = 'public' AND table_name = 'chat_messages'
      ) THEN
        DROP TABLE IF EXISTS "chat_completions" CASCADE;
        ALTER TABLE "chat_messages" RENAME TO "chat_completions";
        ALTER INDEX IF EXISTS "chat_messages_chat_id_position_idx"
          RENAME TO "chat_completions_chat_id_position_idx";
      END IF;
    END
    $migrate_chat_store$;
  `;
  await sql`
    CREATE TABLE IF NOT EXISTS "chat_completions" (
      "chat_id" varchar(255) NOT NULL,
      "id" varchar(255) NOT NULL,
      "parent_id" varchar(255),
      "position" integer NOT NULL,
      "role" varchar(32) NOT NULL,
      "payload" jsonb NOT NULL,
      "is_deleted" boolean NOT NULL DEFAULT false,
      "created_at" timestamp with time zone NOT NULL DEFAULT now(),
      PRIMARY KEY ("chat_id", "id")
    )
  `;
  await sql`
    ALTER TABLE "chat_completions"
      ADD COLUMN IF NOT EXISTS "is_deleted" boolean NOT NULL DEFAULT false
  `;
  await sql`
    ALTER TABLE "chat_completions"
      DROP CONSTRAINT IF EXISTS "chat_completions_chat_id_fkey"
  `;
  await sql`
    CREATE INDEX IF NOT EXISTS "chat_completions_chat_id_position_idx"
      ON "chat_completions" ("chat_id", "position")
  `;
  await sql`
    CREATE TABLE IF NOT EXISTS "completion_usage" (
      "chat_id" varchar(255) NOT NULL,
      "message_id" varchar(255) NOT NULL,
      "user_id" varchar(255) NOT NULL,
      "parent_id" varchar(255),
      "model_id" varchar(255) NOT NULL,
      "input_tokens" integer NOT NULL,
      "output_tokens" integer NOT NULL,
      "total_tokens" integer NOT NULL,
      "reasoning_tokens" integer,
      "cached_input_tokens" integer,
      "cost_usd" numeric(12, 6) NOT NULL,
      "text" text NOT NULL DEFAULT '',
      "is_deleted" boolean NOT NULL DEFAULT false,
      "created_at" timestamp with time zone NOT NULL DEFAULT now(),
      PRIMARY KEY ("chat_id", "message_id")
    )
  `;
  await sql`
    ALTER TABLE "completion_usage"
      ADD COLUMN IF NOT EXISTS "is_deleted" boolean NOT NULL DEFAULT false
  `;
  await sql`
    ALTER TABLE "completion_usage"
      DROP CONSTRAINT IF EXISTS "completion_usage_chat_id_fkey"
  `;
  await sql`
    CREATE INDEX IF NOT EXISTS "completion_usage_user_id_created_at_idx"
      ON "completion_usage" ("user_id", "created_at" DESC)
  `;
  await sql`
    DO $heal_empty_ids$
    DECLARE
      r RECORD;
      new_id text;
    BEGIN
      FOR r IN SELECT "chat_id" FROM "chat_completions" WHERE "id" = '' LOOP
        new_id := md5(random()::text || clock_timestamp()::text || r."chat_id");
        UPDATE "chat_completions" SET "parent_id" = new_id
          WHERE "chat_id" = r."chat_id" AND "parent_id" = '';
        UPDATE "chats" SET "head_id" = new_id
          WHERE "id" = r."chat_id" AND "head_id" = '';
        UPDATE "chat_completions"
          SET "id" = new_id,
              "payload" = jsonb_set("payload", '{id}', to_jsonb(new_id))
          WHERE "chat_id" = r."chat_id" AND "id" = '';
      END LOOP;
    END
    $heal_empty_ids$;
  `;
  await sql`
    CREATE TABLE IF NOT EXISTS "subagents" (
      "id" varchar(255) PRIMARY KEY,
      "chat_id" varchar(255) NOT NULL,
      "user_id" varchar(255) NOT NULL,
      "parent_subagent_id" varchar(255),
      "depth" integer NOT NULL DEFAULT 1,
      "label" varchar(255) NOT NULL,
      "system_prompt" text NOT NULL,
      "user_prompt" text NOT NULL,
      "model_id" varchar(255) NOT NULL,
      "reasoning_effort" varchar(32) NOT NULL DEFAULT 'medium',
      "status" varchar(32) NOT NULL DEFAULT 'pending',
      "summary" text,
      "error" text,
      "head_id" varchar(255),
      "created_at" timestamp with time zone NOT NULL DEFAULT now(),
      "updated_at" timestamp with time zone NOT NULL DEFAULT now()
    )
  `;
  await sql`
    CREATE INDEX IF NOT EXISTS "subagents_chat_id_created_at_idx"
      ON "subagents" ("chat_id", "created_at" ASC)
  `;
  await sql`
    CREATE INDEX IF NOT EXISTS "subagents_parent_idx"
      ON "subagents" ("parent_subagent_id")
  `;
  await sql`
    CREATE TABLE IF NOT EXISTS "subagent_messages" (
      "subagent_id" varchar(255) NOT NULL,
      "id" varchar(255) NOT NULL,
      "parent_id" varchar(255),
      "position" integer NOT NULL,
      "role" varchar(32) NOT NULL,
      "payload" jsonb NOT NULL,
      "created_at" timestamp with time zone NOT NULL DEFAULT now(),
      PRIMARY KEY ("subagent_id", "id")
    )
  `;
  await sql`
    CREATE INDEX IF NOT EXISTS "subagent_messages_subagent_id_position_idx"
      ON "subagent_messages" ("subagent_id", "position")
  `;
  await sql`
    CREATE TABLE IF NOT EXISTS "subagent_injections" (
      "id" varchar(255) PRIMARY KEY,
      "subagent_id" varchar(255) NOT NULL,
      "content" text NOT NULL,
      "consumed" boolean NOT NULL DEFAULT false,
      "created_at" timestamp with time zone NOT NULL DEFAULT now()
    )
  `;
  await sql`
    CREATE INDEX IF NOT EXISTS "subagent_injections_subagent_id_idx"
      ON "subagent_injections" ("subagent_id", "created_at" ASC)
  `;
}

export async function getSql(): Promise<Sql> {
  const sql = getClient();
  if (!schemaReady) {
    schemaReady = ensureSchema(sql).catch((err) => {
      schemaReady = null;
      throw err;
    });
  }
  await schemaReady;
  return sql;
}
