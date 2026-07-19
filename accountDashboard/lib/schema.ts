import {
  pgTable,
  pgSchema,
  varchar,
  timestamp,
  boolean,
  bigint,
  jsonb,
  index,
  integer,
  numeric,
  text,
  primaryKey,
} from "drizzle-orm/pg-core";

export const sensitiveSchema = pgSchema("sensitive");

export const antiFraud = sensitiveSchema
  .table("anti_fraud", {
    id: bigint("id", { mode: "bigint" })
      .primaryKey()
      .generatedAlwaysAsIdentity(),
    hash: varchar("hash", { length: 64 }).notNull().unique(),
    recordedAt: timestamp("recorded_at", { withTimezone: true })
      .defaultNow()
      .notNull(),
  })
  .enableRLS();

export type AntiFraudRecord = typeof antiFraud.$inferSelect;
export type NewAntiFraudRecord = typeof antiFraud.$inferInsert;

export const users = pgTable("users", {
  workosId: varchar("workos_id", { length: 255 }).primaryKey(),
  title: varchar("title", { length: 8 }),
  firstName: varchar("first_name", { length: 255 }),
  lastName: varchar("last_name", { length: 255 }),
  country: varchar("country", { length: 2 }),
  onboardingCompletedAt: timestamp("onboarding_completed_at", {
    withTimezone: true,
  }),
  stripeCustomerId: varchar("stripe_customer_id", { length: 255 }).unique(),
  createdAt: timestamp("created_at", { withTimezone: true })
    .defaultNow()
    .notNull(),
  updatedAt: timestamp("updated_at", { withTimezone: true })
    .defaultNow()
    .notNull(),
}).enableRLS();

export type User = typeof users.$inferSelect;
export type NewUser = typeof users.$inferInsert;

export const stripeWebhookEvents = pgTable("stripe_webhook_events", {
  id: varchar("id", { length: 255 }).primaryKey(),
  type: varchar("type", { length: 255 }).notNull(),
  processed: boolean("processed").default(false).notNull(),
  receivedAt: timestamp("received_at", { withTimezone: true })
    .defaultNow()
    .notNull(),
  processedAt: timestamp("processed_at", { withTimezone: true }),
}).enableRLS();

export type StripeWebhookEvent = typeof stripeWebhookEvents.$inferSelect;

export const creditLedger = pgTable(
  "credit_ledger",
  {
    id: bigint("id", { mode: "bigint" })
      .primaryKey()
      .generatedAlwaysAsIdentity(),
    stripeCustomerId: varchar("stripe_customer_id", { length: 255 }).notNull(),
    entryType: varchar("entry_type", { length: 32 }).notNull(),
    amountMicros: bigint("amount_micros", { mode: "bigint" }).notNull(),
    bucket: varchar("bucket", { length: 255 }).default("plan").notNull(),
    cycleId: varchar("cycle_id", { length: 255 }),
    expiresAt: timestamp("expires_at", { withTimezone: true }),
    idempotencyKey: varchar("idempotency_key", { length: 255 })
      .notNull()
      .unique(),
    metadata: jsonb("metadata")
      .$type<Record<string, unknown>>()
      .default({})
      .notNull(),
    createdAt: timestamp("created_at", { withTimezone: true })
      .defaultNow()
      .notNull(),
  },
  (table) => [
    index("credit_ledger_customer_idx").on(table.stripeCustomerId, table.id),
    index("credit_ledger_cycle_idx").on(table.stripeCustomerId, table.cycleId),
    index("credit_ledger_bucket_idx").on(table.stripeCustomerId, table.bucket),
  ],
).enableRLS();

export type CreditLedgerEntry = typeof creditLedger.$inferSelect;
export type NewCreditLedgerEntry = typeof creditLedger.$inferInsert;

export const chats = pgTable(
  "chats",
  {
    id: varchar("id", { length: 255 }).primaryKey(),
    userId: varchar("user_id", { length: 255 })
      .notNull()
      .references(() => users.workosId, { onDelete: "cascade" }),
    name: varchar("name", { length: 255 }).notNull(),
    icon: varchar("icon", { length: 255 }).notNull(),
    starred: boolean("starred").default(false).notNull(),
    archived: boolean("archived").default(false).notNull(),
    headId: varchar("head_id", { length: 255 }),
    createdAt: timestamp("created_at", { withTimezone: true })
      .defaultNow()
      .notNull(),
    updatedAt: timestamp("updated_at", { withTimezone: true })
      .defaultNow()
      .notNull(),
  },
  (table) => [
    index("chats_user_id_updated_at_idx").on(table.userId, table.updatedAt),
  ],
).enableRLS();

export type Chat = typeof chats.$inferSelect;
export type NewChat = typeof chats.$inferInsert;

export const chatCompletions = pgTable(
  "chat_completions",
  {
    chatId: varchar("chat_id", { length: 255 })
      .notNull()
      .references(() => chats.id, { onDelete: "cascade" }),
    id: varchar("id", { length: 255 }).notNull(),
    parentId: varchar("parent_id", { length: 255 }),
    position: integer("position").notNull(),
    role: varchar("role", { length: 32 }).notNull(),
    payload: jsonb("payload").notNull(),
    isDeleted: boolean("is_deleted").default(false).notNull(),
    createdAt: timestamp("created_at", { withTimezone: true })
      .defaultNow()
      .notNull(),
  },
  (table) => [
    primaryKey({ columns: [table.chatId, table.id] }),
    index("chat_completions_chat_id_position_idx").on(
      table.chatId,
      table.position,
    ),
  ],
).enableRLS();

export type ChatCompletion = typeof chatCompletions.$inferSelect;
export type NewChatCompletion = typeof chatCompletions.$inferInsert;

export const completionUsage = pgTable(
  "completion_usage",
  {
    chatId: varchar("chat_id", { length: 255 }).notNull(),
    messageId: varchar("message_id", { length: 255 }).notNull(),
    userId: varchar("user_id", { length: 255 }).notNull(),
    parentId: varchar("parent_id", { length: 255 }),
    modelId: varchar("model_id", { length: 255 }).notNull(),
    inputTokens: integer("input_tokens").notNull(),
    outputTokens: integer("output_tokens").notNull(),
    totalTokens: integer("total_tokens").notNull(),
    reasoningTokens: integer("reasoning_tokens"),
    cachedInputTokens: integer("cached_input_tokens"),
    costUsd: numeric("cost_usd", { precision: 12, scale: 6 }).notNull(),
    text: text("text").default("").notNull(),
    isDeleted: boolean("is_deleted").default(false).notNull(),
    createdAt: timestamp("created_at", { withTimezone: true })
      .defaultNow()
      .notNull(),
  },
  (table) => [
    primaryKey({ columns: [table.chatId, table.messageId] }),
    index("completion_usage_user_id_created_at_idx").on(
      table.userId,
      table.createdAt,
    ),
  ],
).enableRLS();

export type CompletionUsage = typeof completionUsage.$inferSelect;
export type NewCompletionUsage = typeof completionUsage.$inferInsert;
