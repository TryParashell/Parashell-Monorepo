CREATE TABLE IF NOT EXISTS "users" (
  "id" text PRIMARY KEY,
  "workos_id" varchar(255) NOT NULL UNIQUE,
  "email" varchar(255) NOT NULL,
  "title" varchar(8),
  "first_name" varchar(255),
  "last_name" varchar(255),
  "profile_picture_url" text,
  "country" varchar(2),
  "onboarding_completed_at" timestamp with time zone,
  "stripe_customer_id" varchar(255) UNIQUE,
  "created_at" timestamp with time zone NOT NULL DEFAULT now(),
  "updated_at" timestamp with time zone NOT NULL DEFAULT now()
);
