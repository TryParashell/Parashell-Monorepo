-- This runs once, alter table and drop statements not permitted, create a migration with Drizzle!

CREATE TABLE IF NOT EXISTS "users" (
  "workos_id" varchar(255) PRIMARY KEY,
  "title" varchar(8),
  "first_name" varchar(255),
  "last_name" varchar(255),
  "country" varchar(2),
  "onboarding_completed_at" timestamp with time zone,
  "stripe_customer_id" varchar(255) UNIQUE,
  "created_at" timestamp with time zone NOT NULL DEFAULT now(),
  "updated_at" timestamp with time zone NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS "stripe_webhook_events" (
  "id" varchar(255) PRIMARY KEY,
  "type" varchar(255) NOT NULL,
  "processed" boolean NOT NULL DEFAULT false,
  "received_at" timestamp with time zone NOT NULL DEFAULT now(),
  "processed_at" timestamp with time zone
);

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
);

CREATE INDEX IF NOT EXISTS "chats_user_id_updated_at_idx"
  ON "chats" ("user_id", "updated_at" DESC);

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
);

CREATE INDEX IF NOT EXISTS "chat_completions_chat_id_position_idx"
  ON "chat_completions" ("chat_id", "position");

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
);

CREATE INDEX IF NOT EXISTS "completion_usage_user_id_created_at_idx"
  ON "completion_usage" ("user_id", "created_at" DESC);

CREATE TABLE IF NOT EXISTS "credit_ledger" (
  "id" bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  "stripe_customer_id" varchar(255) NOT NULL,
  "entry_type" varchar(32) NOT NULL,
  "amount_micros" bigint NOT NULL,
  "bucket" varchar(255) NOT NULL DEFAULT 'plan',
  "cycle_id" varchar(255),
  "expires_at" timestamp with time zone,
  "idempotency_key" varchar(255) NOT NULL UNIQUE,
  "metadata" jsonb NOT NULL DEFAULT '{}'::jsonb,
  "created_at" timestamp with time zone NOT NULL DEFAULT now(),
  CONSTRAINT "credit_ledger_entry_type_check" CHECK (
    "entry_type" IN ('grant', 'debit', 'expire', 'adjustment', 'refund')
  )
);

CREATE INDEX IF NOT EXISTS "credit_ledger_customer_idx"
  ON "credit_ledger" ("stripe_customer_id", "id");

CREATE INDEX IF NOT EXISTS "credit_ledger_cycle_idx"
  ON "credit_ledger" ("stripe_customer_id", "cycle_id");

CREATE INDEX IF NOT EXISTS "credit_ledger_bucket_idx"
  ON "credit_ledger" ("stripe_customer_id", "bucket");

CREATE SCHEMA IF NOT EXISTS "sensitive";

CREATE TABLE IF NOT EXISTS "sensitive"."anti_fraud" (
  "id" bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  "hash" varchar(64) NOT NULL UNIQUE,
  "recorded_at" timestamp with time zone NOT NULL DEFAULT now()
);

CREATE OR REPLACE FUNCTION "sensitive"."anti_fraud_reject_mutation"()
  RETURNS trigger AS $$
BEGIN
  RAISE EXCEPTION 'sensitive.anti_fraud is append-only';
END;
$$ LANGUAGE plpgsql;

CREATE OR REPLACE TRIGGER "anti_fraud_no_update"
  BEFORE UPDATE ON "sensitive"."anti_fraud"
  FOR EACH ROW EXECUTE FUNCTION "sensitive"."anti_fraud_reject_mutation"();

CREATE OR REPLACE TRIGGER "anti_fraud_no_delete"
  BEFORE DELETE ON "sensitive"."anti_fraud"
  FOR EACH ROW EXECUTE FUNCTION "sensitive"."anti_fraud_reject_mutation"();

ALTER TABLE "users" ENABLE ROW LEVEL SECURITY;
ALTER TABLE "stripe_webhook_events" ENABLE ROW LEVEL SECURITY;
ALTER TABLE "chats" ENABLE ROW LEVEL SECURITY;
ALTER TABLE "chat_completions" ENABLE ROW LEVEL SECURITY;
ALTER TABLE "completion_usage" ENABLE ROW LEVEL SECURITY;
ALTER TABLE "credit_ledger" ENABLE ROW LEVEL SECURITY;
ALTER TABLE "sensitive"."anti_fraud" ENABLE ROW LEVEL SECURITY;