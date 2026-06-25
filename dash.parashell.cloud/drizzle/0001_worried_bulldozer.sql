ALTER TABLE "authorization_codes" DISABLE ROW LEVEL SECURITY;--> statement-breakpoint
DROP TABLE "authorization_codes" CASCADE;--> statement-breakpoint
ALTER TABLE "users" DROP CONSTRAINT "users_workos_id_unique";--> statement-breakpoint
ALTER TABLE "users" DROP COLUMN "id";--> statement-breakpoint
ALTER TABLE "users" ADD PRIMARY KEY ("workos_id");--> statement-breakpoint
ALTER TABLE "users" DROP COLUMN "email";--> statement-breakpoint
ALTER TABLE "users" DROP COLUMN "first_name";--> statement-breakpoint
ALTER TABLE "users" DROP COLUMN "last_name";--> statement-breakpoint
ALTER TABLE "users" DROP COLUMN "profile_picture_url";
