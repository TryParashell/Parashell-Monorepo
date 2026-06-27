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
