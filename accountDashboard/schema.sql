CREATE TABLE IF NOT EXISTS "users" (
  "workos_id" varchar(255) PRIMARY KEY,
  "title" varchar(8),
  "first_name" varchar(255),
  "last_name" varchar(255),
  "country" varchar(2),
  "onboarding_completed_at" timestamp with time zone,
  "stripe_customer_id" varchar(255) UNIQUE,
  "overages_enabled" boolean NOT NULL DEFAULT false,
  "monthly_overage_limit_micros" bigint,
  "created_at" timestamp with time zone NOT NULL DEFAULT now(),
  "updated_at" timestamp with time zone NOT NULL DEFAULT now()
);

ALTER TABLE "users"
  ADD COLUMN IF NOT EXISTS "overages_enabled" boolean NOT NULL DEFAULT false;

ALTER TABLE "users"
  ADD COLUMN IF NOT EXISTS "monthly_overage_limit_micros" bigint;

ALTER TABLE "users"
  DROP COLUMN IF EXISTS "overage_settlement_invoice_id";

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

ALTER TABLE "chat_completions"
  ADD COLUMN IF NOT EXISTS "is_deleted" boolean NOT NULL DEFAULT false;

ALTER TABLE "chat_completions"
  DROP CONSTRAINT IF EXISTS "chat_completions_chat_id_fkey";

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

ALTER TABLE "completion_usage"
  ADD COLUMN IF NOT EXISTS "is_deleted" boolean NOT NULL DEFAULT false;

ALTER TABLE "completion_usage"
  DROP CONSTRAINT IF EXISTS "completion_usage_chat_id_fkey";

CREATE INDEX IF NOT EXISTS "completion_usage_user_id_created_at_idx"
  ON "completion_usage" ("user_id", "created_at" DESC);

CREATE TABLE IF NOT EXISTS "credit_ledger" (
  "id" bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  "stripe_customer_id" varchar(255) NOT NULL,
  "entry_type" varchar(32) NOT NULL,
  "amount_micros" bigint NOT NULL,
  "cycle_id" varchar(255),
  "idempotency_key" varchar(255) NOT NULL UNIQUE,
  "metadata" jsonb NOT NULL DEFAULT '{}'::jsonb,
  "created_at" timestamp with time zone NOT NULL DEFAULT now(),
  CONSTRAINT "credit_ledger_entry_type_check" CHECK (
    "entry_type" IN ('grant', 'debit', 'overage_debit', 'overage_settlement', 'expire', 'adjustment', 'refund')
  )
);

ALTER TABLE "credit_ledger"
  DROP CONSTRAINT IF EXISTS "credit_ledger_entry_type_check";

ALTER TABLE "credit_ledger"
  ADD CONSTRAINT "credit_ledger_entry_type_check" CHECK (
    "entry_type" IN ('grant', 'debit', 'overage_debit', 'overage_settlement', 'expire', 'adjustment', 'refund')
  );

CREATE INDEX IF NOT EXISTS "credit_ledger_customer_idx"
  ON "credit_ledger" ("stripe_customer_id", "id");

CREATE INDEX IF NOT EXISTS "credit_ledger_cycle_idx"
  ON "credit_ledger" ("stripe_customer_id", "cycle_id");

CREATE TABLE IF NOT EXISTS "overage_settlements" (
  "invoice_id" varchar(255) PRIMARY KEY,
  "stripe_customer_id" varchar(255) NOT NULL,
  "cycle_id" varchar(255),
  "amount_micros" bigint NOT NULL,
  "status" varchar(32) NOT NULL,
  "created_at" timestamp with time zone NOT NULL DEFAULT now(),
  "updated_at" timestamp with time zone NOT NULL DEFAULT now(),
  CONSTRAINT "overage_settlements_status_check" CHECK (
    "status" IN ('open', 'paid', 'voided', 'uncollectible')
  )
);

CREATE INDEX IF NOT EXISTS "overage_settlements_customer_status_idx"
  ON "overage_settlements" ("stripe_customer_id", "status");
