ALTER TABLE "chat_completions" ADD COLUMN "model_id" varchar(255);--> statement-breakpoint
ALTER TABLE "chat_completions" ADD COLUMN "input_tokens" integer;--> statement-breakpoint
ALTER TABLE "chat_completions" ADD COLUMN "output_tokens" integer;--> statement-breakpoint
ALTER TABLE "chat_completions" ADD COLUMN "total_tokens" integer;--> statement-breakpoint
ALTER TABLE "chat_completions" ADD COLUMN "reasoning_tokens" integer;--> statement-breakpoint
ALTER TABLE "chat_completions" ADD COLUMN "cached_input_tokens" integer;--> statement-breakpoint
UPDATE "chat_completions" cc SET "model_id" = cu."model_id", "input_tokens" = cu."input_tokens", "output_tokens" = cu."output_tokens", "total_tokens" = cu."total_tokens", "reasoning_tokens" = cu."reasoning_tokens", "cached_input_tokens" = cu."cached_input_tokens" FROM "completion_usage" cu WHERE cu."chat_id" = cc."chat_id" AND cu."message_id" = cc."id";--> statement-breakpoint
DROP INDEX IF EXISTS "completion_usage_user_id_created_at_idx";--> statement-breakpoint
DROP TABLE "completion_usage" CASCADE;--> statement-breakpoint
CREATE INDEX "credit_ledger_message_idx" ON "credit_ledger" USING btree ("stripe_customer_id",("metadata"->>'messageId'));--> statement-breakpoint
CREATE INDEX "credit_ledger_chat_idx" ON "credit_ledger" USING btree ("stripe_customer_id",("metadata"->>'chatId'));
