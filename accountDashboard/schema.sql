CREATE TABLE IF NOT EXISTS "users" (
  "workos_id" varchar(255) PRIMARY KEY,
  "title" varchar(8),
  "first_name" varchar(255),
  "last_name" varchar(255),
  "country" varchar(2),
  "onboarding_completed_at" timestamp with time zone,
  "stripe_customer_id" varchar(255) UNIQUE,
  "overages_enabled" boolean NOT NULL DEFAULT false,
  "created_at" timestamp with time zone NOT NULL DEFAULT now(),
  "updated_at" timestamp with time zone NOT NULL DEFAULT now()
);

ALTER TABLE "users"
  ADD COLUMN IF NOT EXISTS "overages_enabled" boolean NOT NULL DEFAULT false;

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
  "chat_id" varchar(255) NOT NULL REFERENCES "chats"("id") ON DELETE CASCADE,
  "id" varchar(255) NOT NULL,
  "parent_id" varchar(255),
  "position" integer NOT NULL,
  "role" varchar(32) NOT NULL,
  "payload" jsonb NOT NULL,
  "created_at" timestamp with time zone NOT NULL DEFAULT now(),
  PRIMARY KEY ("chat_id", "id")
);

CREATE INDEX IF NOT EXISTS "chat_completions_chat_id_position_idx"
  ON "chat_completions" ("chat_id", "position");

CREATE TABLE IF NOT EXISTS "completion_usage" (
  "chat_id" varchar(255) NOT NULL REFERENCES "chats"("id") ON DELETE CASCADE,
  "message_id" varchar(255) NOT NULL,
  "user_id" varchar(255) NOT NULL,
  "parent_id" varchar(255),
  "model_id" varchar(255),
  "input_tokens" integer,
  "output_tokens" integer,
  "total_tokens" integer,
  "reasoning_tokens" integer,
  "cached_input_tokens" integer,
  "cost_usd" numeric(12, 6),
  "text" text NOT NULL DEFAULT '',
  "created_at" timestamp with time zone NOT NULL DEFAULT now(),
  PRIMARY KEY ("chat_id", "message_id")
);

CREATE INDEX IF NOT EXISTS "completion_usage_user_id_created_at_idx"
  ON "completion_usage" ("user_id", "created_at" DESC);
