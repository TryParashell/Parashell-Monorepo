import {
  pgTable,
  text,
  timestamp,
  varchar,
  boolean,
  index,
} from "drizzle-orm/pg-core";

export const users = pgTable("users", {
  id: text("id").primaryKey(),
  workosId: varchar("workos_id", { length: 255 }).notNull().unique(),
  email: varchar("email", { length: 255 }).notNull(),
  firstName: varchar("first_name", { length: 255 }),
  lastName: varchar("last_name", { length: 255 }),
  profilePictureUrl: text("profile_picture_url"),
  country: varchar("country", { length: 2 }),
  onboardingCompletedAt: timestamp("onboarding_completed_at", {
    withTimezone: true,
  }),
  stripeCustomerId: varchar("stripe_customer_id", { length: 255 }).unique(),
  subscriptionId: varchar("subscription_id", { length: 255 }),
  subscriptionStatus: varchar("subscription_status", { length: 50 }),
  planName: varchar("plan_name", { length: 50 }).default("free").notNull(),
  currentPeriodEnd: timestamp("current_period_end", { withTimezone: true }),
  createdAt: timestamp("created_at", { withTimezone: true })
    .defaultNow()
    .notNull(),
  updatedAt: timestamp("updated_at", { withTimezone: true })
    .defaultNow()
    .notNull(),
});

export type User = typeof users.$inferSelect;
export type NewUser = typeof users.$inferInsert;

export const authorizationCodes = pgTable("authorization_codes", {
  id: text("id").primaryKey(),
  code: varchar("code", { length: 128 }).notNull().unique(),
  workosId: varchar("workos_id", { length: 255 }).notNull(),
  accessToken: text("access_token").notNull(),
  codeChallenge: text("code_challenge").notNull(),
  codeChallengeMethod: varchar("code_challenge_method", {
    length: 10,
  }).notNull(),
  redirectUri: text("redirect_uri").notNull(),
  used: boolean("used").default(false).notNull(),
  expiresAt: timestamp("expires_at", { withTimezone: true }).notNull(),
  createdAt: timestamp("created_at", { withTimezone: true })
    .defaultNow()
    .notNull(),
});

export type AuthorizationCode = typeof authorizationCodes.$inferSelect;

export const processedWebhookEvents = pgTable(
  "processed_webhook_events",
  {
    eventId: varchar("event_id", { length: 255 }).primaryKey(),
    eventType: varchar("event_type", { length: 100 }).notNull(),
    processedAt: timestamp("processed_at", { withTimezone: true })
      .defaultNow()
      .notNull(),
  },
  (table) => [index("idx_processed_webhook_events_processed_at").on(table.processedAt)]
);
