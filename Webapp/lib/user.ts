import { getDb } from "@/lib/db";
import { users, phoneVerifications, supportTickets } from "@/lib/schema";
import { eq, and, sql } from "drizzle-orm";

export async function getUserByWorkosId(workosId: string) {
  if (!workosId || typeof workosId !== "string") {
    return null;
  }

  const db = await getDb();
  const result = await db
    .select()
    .from(users)
    .where(eq(users.workosId, workosId))
    .limit(1);

  return result[0] ?? null;
}

export async function createUser(data: {
  workosId: string;
  email: string;
  firstName: string | null;
  lastName: string | null;
  profilePictureUrl: string | null;
}) {
  if (!data.workosId || !data.email) {
    throw new Error("workosId and email are required to create a user");
  }

  const db = await getDb();
  const id = crypto.randomUUID();
  const now = new Date();

  const result = await db
    .insert(users)
    .values({
      id,
      workosId: data.workosId,
      email: data.email,
      firstName: data.firstName,
      lastName: data.lastName,
      profilePictureUrl: data.profilePictureUrl,
      createdAt: now,
      updatedAt: now,
    })
    .returning();

  return result[0];
}

export async function ensureUser(workosUser: {
  id: string;
  email: string;
  firstName: string | null;
  lastName: string | null;
  profilePictureUrl: string | null;
}) {
  if (!workosUser.id || !workosUser.email) {
    throw new Error("WorkOS user id and email are required");
  }

  const db = await getDb();
  const existing = await getUserByWorkosId(workosUser.id);

  if (existing) {
    const updated = await db
      .update(users)
      .set({
        email: workosUser.email,
        firstName: workosUser.firstName,
        lastName: workosUser.lastName,
        profilePictureUrl: workosUser.profilePictureUrl,
        updatedAt: new Date(),
      })
      .where(eq(users.workosId, workosUser.id))
      .returning();

    return updated[0];
  }

  return createUser({
    workosId: workosUser.id,
    email: workosUser.email,
    firstName: workosUser.firstName,
    lastName: workosUser.lastName,
    profilePictureUrl: workosUser.profilePictureUrl,
  });
}

export async function saveOnboardingProfile(data: {
  workosId: string;
  firstName: string;
  lastName: string;
  country: string;
}) {
  if (!data.workosId) {
    throw new Error("workosId is required to save onboarding profile");
  }

  const db = await getDb();
  const result = await db
    .update(users)
    .set({
      firstName: data.firstName,
      lastName: data.lastName,
      country: data.country,
      updatedAt: new Date(),
    })
    .where(eq(users.workosId, data.workosId))
    .returning();

  return result[0] ?? null;
}

export async function isPhoneHashTaken(
  phoneHash: string,
  exceptWorkosId: string
): Promise<boolean> {
  if (!phoneHash) {
    throw new Error("phoneHash is required");
  }

  const db = await getDb();
  const rows = await db
    .select({ workosId: users.workosId })
    .from(users)
    .where(eq(users.phoneHash, phoneHash))
    .limit(1);

  const owner = rows[0];
  if (!owner) {
    return false;
  }
  return owner.workosId !== exceptWorkosId;
}

export async function setUserPhoneVerified(data: {
  workosId: string;
  phoneHash: string;
}) {
  if (!data.workosId || !data.phoneHash) {
    throw new Error("workosId and phoneHash are required");
  }

  const db = await getDb();
  const result = await db
    .update(users)
    .set({
      phoneHash: data.phoneHash,
      phoneVerifiedAt: new Date(),
      updatedAt: new Date(),
    })
    .where(eq(users.workosId, data.workosId))
    .returning();

  return result[0] ?? null;
}

export async function recordPhoneCodeSent(data: {
  workosId: string;
  phoneHash: string;
  phoneE164: string;
  codeHash: string;
  expiresAt: Date;
}) {
  if (!data.workosId || !data.codeHash) {
    throw new Error("workosId and codeHash are required");
  }

  const db = await getDb();
  const id = crypto.randomUUID();
  const now = new Date();

  const result = await db
    .insert(phoneVerifications)
    .values({
      id,
      workosId: data.workosId,
      phoneHash: data.phoneHash,
      phoneE164: data.phoneE164,
      codeHash: data.codeHash,
      attempts: 0,
      sendsCount: 1,
      lastSentAt: now,
      lockedAt: null,
      expiresAt: data.expiresAt,
      createdAt: now,
    })
    .onConflictDoUpdate({
      target: phoneVerifications.workosId,
      set: {
        phoneHash: data.phoneHash,
        phoneE164: data.phoneE164,
        codeHash: data.codeHash,
        attempts: 0,
        sendsCount: sql`${phoneVerifications.sendsCount} + 1`,
        lastSentAt: now,
        expiresAt: data.expiresAt,
      },
    })
    .returning({ sendsCount: phoneVerifications.sendsCount });

  return result[0]?.sendsCount ?? 1;
}

export async function lockPhoneVerification(workosId: string) {
  if (!workosId) {
    throw new Error("workosId is required");
  }

  const db = await getDb();
  const result = await db
    .update(phoneVerifications)
    .set({
      codeHash: null,
      expiresAt: null,
      lockedAt: new Date(),
    })
    .where(eq(phoneVerifications.workosId, workosId))
    .returning();

  return result[0] ?? null;
}

export async function getPhoneVerification(workosId: string) {
  if (!workosId) {
    return null;
  }

  const db = await getDb();
  const result = await db
    .select()
    .from(phoneVerifications)
    .where(eq(phoneVerifications.workosId, workosId))
    .limit(1);

  return result[0] ?? null;
}

export async function incrementPhoneVerificationAttempts(
  workosId: string
): Promise<number> {
  const db = await getDb();
  const result = await db
    .update(phoneVerifications)
    .set({ attempts: sql`${phoneVerifications.attempts} + 1` })
    .where(eq(phoneVerifications.workosId, workosId))
    .returning({ attempts: phoneVerifications.attempts });

  return result[0]?.attempts ?? 0;
}

export async function clearPhoneVerificationCode(
  workosId: string
): Promise<void> {
  if (!workosId) {
    return;
  }

  const db = await getDb();
  await db
    .update(phoneVerifications)
    .set({ codeHash: null, expiresAt: null, attempts: 0 })
    .where(eq(phoneVerifications.workosId, workosId));
}

function generateTicketReference(): string {
  const random = crypto.randomUUID().replace(/-/g, "").slice(0, 8).toUpperCase();
  return `PS-${random}`;
}

export async function logSupportTicket(data: {
  workosId: string;
  category: string;
  details: string;
}) {
  if (!data.workosId || !data.category) {
    throw new Error("workosId and category are required");
  }

  const db = await getDb();

  const existing = await db
    .select()
    .from(supportTickets)
    .where(
      and(
        eq(supportTickets.workosId, data.workosId),
        eq(supportTickets.category, data.category)
      )
    )
    .limit(1);

  if (existing[0]) {
    return existing[0];
  }

  const id = crypto.randomUUID();
  const reference = generateTicketReference();

  const result = await db
    .insert(supportTickets)
    .values({
      id,
      workosId: data.workosId,
      category: data.category,
      reference,
      details: data.details,
      status: "open",
      createdAt: new Date(),
    })
    .onConflictDoNothing({
      target: [supportTickets.workosId, supportTickets.category],
    })
    .returning();

  if (result[0]) {
    return result[0];
  }

  const afterConflict = await db
    .select()
    .from(supportTickets)
    .where(
      and(
        eq(supportTickets.workosId, data.workosId),
        eq(supportTickets.category, data.category)
      )
    )
    .limit(1);

  return afterConflict[0] ?? null;
}

export async function getOpenSupportTicket(
  workosId: string,
  category: string
) {
  if (!workosId || !category) {
    return null;
  }

  const db = await getDb();
  const result = await db
    .select()
    .from(supportTickets)
    .where(
      and(
        eq(supportTickets.workosId, workosId),
        eq(supportTickets.category, category)
      )
    )
    .limit(1);

  return result[0] ?? null;
}

export async function completeOnboarding(workosId: string) {
  if (!workosId) {
    throw new Error("workosId is required to complete onboarding");
  }

  const db = await getDb();
  const result = await db
    .update(users)
    .set({
      onboardingCompletedAt: new Date(),
      updatedAt: new Date(),
    })
    .where(eq(users.workosId, workosId))
    .returning();

  return result[0] ?? null;
}

export async function setUserStripeCustomerId(
  workosId: string,
  stripeCustomerId: string
) {
  if (!workosId || !stripeCustomerId) {
    throw new Error("workosId and stripeCustomerId are required");
  }

  const db = await getDb();
  const result = await db
    .update(users)
    .set({
      stripeCustomerId,
      updatedAt: new Date(),
    })
    .where(eq(users.workosId, workosId))
    .returning();

  return result[0] ?? null;
}
