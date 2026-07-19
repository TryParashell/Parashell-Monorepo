import {
  pgTable,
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
  overagesEnabled: boolean("overages_enabled").default(false).notNull(),
  monthlyOverageLimitMicros: bigint("monthly_overage_limit_micros", {
    mode: "bigint",
  }),
  createdAt: timestamp("created_at", { withTimezone: true })
    .defaultNow()
    .notNull(),
  updatedAt: timestamp("updated_at", { withTimezone: true })
    .defaultNow()
    .notNull(),
});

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
});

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
    cycleId: varchar("cycle_id", { length: 255 }),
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
  ],
);

export type CreditLedgerEntry = typeof creditLedger.$inferSelect;
export type NewCreditLedgerEntry = typeof creditLedger.$inferInsert;

export const overageSettlements = pgTable(
  "overage_settlements",
  {
    invoiceId: varchar("invoice_id", { length: 255 }).primaryKey(),
    stripeCustomerId: varchar("stripe_customer_id", { length: 255 }).notNull(),
    cycleId: varchar("cycle_id", { length: 255 }),
    amountMicros: bigint("amount_micros", { mode: "bigint" }).notNull(),
    status: varchar("status", { length: 32 }).notNull(),
    createdAt: timestamp("created_at", { withTimezone: true })
      .defaultNow()
      .notNull(),
    updatedAt: timestamp("updated_at", { withTimezone: true })
      .defaultNow()
      .notNull(),
  },
  (table) => [
    index("overage_settlements_customer_status_idx").on(
      table.stripeCustomerId,
      table.status,
    ),
  ],
);

export type OverageSettlement = typeof overageSettlements.$inferSelect;
export type NewOverageSettlement = typeof overageSettlements.$inferInsert;

export const chats = pgTable(
  "chats",
  {
    id: varchar("id", { length: 255 }).primaryKey(),
    userId: varchar("user_id", { length: 255 }).notNull(),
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
);

export type Chat = typeof chats.$inferSelect;
export type NewChat = typeof chats.$inferInsert;

export const chatCompletions = pgTable(
  "chat_completions",
  {
    chatId: varchar("chat_id", { length: 255 }).notNull(),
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
);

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
);

export type CompletionUsage = typeof completionUsage.$inferSelect;
export type NewCompletionUsage = typeof completionUsage.$inferInsert;
