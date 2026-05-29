import {
  pgTable,
  text,
  timestamp,
  varchar,
  boolean,
  integer,
  uniqueIndex,
} from "drizzle-orm/pg-core";

export const users = pgTable("users", {
  id: text("id").primaryKey(),
  workosId: varchar("workos_id", { length: 255 }).notNull().unique(),
  email: varchar("email", { length: 255 }).notNull(),
  firstName: varchar("first_name", { length: 255 }),
  lastName: varchar("last_name", { length: 255 }),
  profilePictureUrl: text("profile_picture_url"),
  country: varchar("country", { length: 2 }),
  phoneHash: varchar("phone_hash", { length: 32 }).unique(),
  phoneVerifiedAt: timestamp("phone_verified_at", { withTimezone: true }),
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

export const phoneVerifications = pgTable("phone_verifications", {
  id: text("id").primaryKey(),
  workosId: varchar("workos_id", { length: 255 }).notNull().unique(),
  phoneHash: varchar("phone_hash", { length: 32 }).notNull(),
  phoneE164: varchar("phone_e164", { length: 20 }).notNull(),
  codeHash: varchar("code_hash", { length: 64 }),
  attempts: integer("attempts").default(0).notNull(),
  sendsCount: integer("sends_count").default(0).notNull(),
  lastSentAt: timestamp("last_sent_at", { withTimezone: true }),
  lockedAt: timestamp("locked_at", { withTimezone: true }),
  expiresAt: timestamp("expires_at", { withTimezone: true }),
  createdAt: timestamp("created_at", { withTimezone: true })
    .defaultNow()
    .notNull(),
});

export type PhoneVerification = typeof phoneVerifications.$inferSelect;

export const supportTickets = pgTable(
  "support_tickets",
  {
    id: text("id").primaryKey(),
    workosId: varchar("workos_id", { length: 255 }).notNull(),
    category: varchar("category", { length: 64 }).notNull(),
    reference: varchar("reference", { length: 64 }).notNull().unique(),
    details: text("details"),
    status: varchar("status", { length: 32 }).default("open").notNull(),
    createdAt: timestamp("created_at", { withTimezone: true })
      .defaultNow()
      .notNull(),
  },
  (table) => [
    uniqueIndex("idx_support_tickets_workos_category").on(
      table.workosId,
      table.category
    ),
  ]
);

export type SupportTicket = typeof supportTickets.$inferSelect;

