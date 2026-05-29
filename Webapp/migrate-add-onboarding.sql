ALTER TABLE "users" ADD COLUMN IF NOT EXISTS "country" varchar(2);
ALTER TABLE "users" ADD COLUMN IF NOT EXISTS "onboarding_completed_at" timestamp with time zone;
