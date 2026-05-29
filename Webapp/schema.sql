CREATE TABLE IF NOT EXISTS "users" (
  "id" text PRIMARY KEY,
  "workos_id" varchar(255) NOT NULL UNIQUE,
  "email" varchar(255) NOT NULL,
  "first_name" varchar(255),
  "last_name" varchar(255),
  "profile_picture_url" text,
  "country" varchar(2),
  "onboarding_completed_at" timestamp with time zone,
  "stripe_customer_id" varchar(255) UNIQUE,
  "subscription_id" varchar(255),
  "subscription_status" varchar(50),
  "plan_name" varchar(50) NOT NULL DEFAULT 'free',
  "current_period_end" timestamp with time zone,
  "created_at" timestamp with time zone NOT NULL DEFAULT now(),
  "updated_at" timestamp with time zone NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS "authorization_codes" (
  "id" text PRIMARY KEY,
  "code" varchar(128) NOT NULL UNIQUE,
  "workos_id" varchar(255) NOT NULL,
  "access_token" text NOT NULL,
  "code_challenge" text NOT NULL,
  "code_challenge_method" varchar(10) NOT NULL,
  "redirect_uri" text NOT NULL,
  "used" boolean NOT NULL DEFAULT false,
  "expires_at" timestamp with time zone NOT NULL,
  "created_at" timestamp with time zone NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS "processed_webhook_events" (
  "event_id" varchar(255) PRIMARY KEY,
  "event_type" varchar(100) NOT NULL,
  "processed_at" timestamp with time zone NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS "idx_processed_webhook_events_processed_at"
  ON "processed_webhook_events" ("processed_at");
