CREATE TABLE IF NOT EXISTS "users" (
  "id" text PRIMARY KEY,
  "workos_id" varchar(255) NOT NULL UNIQUE,
  "email" varchar(255) NOT NULL,
  "first_name" varchar(255),
  "last_name" varchar(255),
  "profile_picture_url" text,
  "country" varchar(2),
  "phone_hash" varchar(32) UNIQUE,
  "phone_verified_at" timestamp with time zone,
  "onboarding_completed_at" timestamp with time zone,
  "stripe_customer_id" varchar(255) UNIQUE,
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

CREATE TABLE IF NOT EXISTS "phone_verifications" (
  "id" text PRIMARY KEY,
  "workos_id" varchar(255) NOT NULL UNIQUE,
  "phone_hash" varchar(32) NOT NULL,
  "phone_e164" varchar(20) NOT NULL,
  "code_hash" varchar(64),
  "attempts" integer NOT NULL DEFAULT 0,
  "sends_count" integer NOT NULL DEFAULT 0,
  "last_sent_at" timestamp with time zone,
  "locked_at" timestamp with time zone,
  "expires_at" timestamp with time zone,
  "created_at" timestamp with time zone NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS "support_tickets" (
  "id" text PRIMARY KEY,
  "workos_id" varchar(255) NOT NULL,
  "category" varchar(64) NOT NULL,
  "reference" varchar(64) NOT NULL UNIQUE,
  "details" text,
  "status" varchar(32) NOT NULL DEFAULT 'open',
  "created_at" timestamp with time zone NOT NULL DEFAULT now()
);

CREATE UNIQUE INDEX IF NOT EXISTS "idx_support_tickets_workos_category"
  ON "support_tickets" ("workos_id", "category");
