import {
  pgTable,
  varchar,
  timestamp,
  boolean,
  bigint,
  jsonb,
  index,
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
