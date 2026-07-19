import { getDb } from "@/lib/db";
import {
  users,
  chats,
  chatCompletions,
  completionUsage,
  creditLedger,
} from "@/lib/schema";
import { eq, inArray } from "drizzle-orm";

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

export async function getUserByStripeCustomerId(stripeCustomerId: string) {
  if (!stripeCustomerId || typeof stripeCustomerId !== "string") {
    return null;
  }

  const db = await getDb();
  const result = await db
    .select()
    .from(users)
    .where(eq(users.stripeCustomerId, stripeCustomerId))
    .limit(1);

  return result[0] ?? null;
}

export async function ensureUser(workosId: string) {
  if (!workosId || typeof workosId !== "string") {
    throw new Error("workosId is required");
  }

  const db = await getDb();
  const now = new Date();

  const result = await db
    .insert(users)
    .values({
      workosId,
      createdAt: now,
      updatedAt: now,
    })
    .onConflictDoUpdate({
      target: users.workosId,
      set: { updatedAt: now },
    })
    .returning();

  return result[0];
}

export async function saveOnboardingProfile(data: {
  workosId: string;
  title: string;
  firstName: string;
  lastName: string;
  country: string;
}) {
  if (!data.workosId) {
    throw new Error("workosId is required to save onboarding profile");
  }

  const db = await getDb();
  const now = new Date();

  const result = await db
    .insert(users)
    .values({
      workosId: data.workosId,
      title: data.title,
      firstName: data.firstName,
      lastName: data.lastName,
      country: data.country,
      createdAt: now,
      updatedAt: now,
    })
    .onConflictDoUpdate({
      target: users.workosId,
      set: {
        title: data.title,
        firstName: data.firstName,
        lastName: data.lastName,
        country: data.country,
        updatedAt: now,
      },
    })
    .returning();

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
  stripeCustomerId: string,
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

export async function setOveragesEnabled(workosId: string, enabled: boolean) {
  if (!workosId) {
    throw new Error("workosId is required to update overages preference");
  }

  const db = await getDb();
  const result = await db
    .update(users)
    .set({
      overagesEnabled: enabled,
      updatedAt: new Date(),
    })
    .where(eq(users.workosId, workosId))
    .returning();

  return result[0] ?? null;
}

export async function setMonthlyOverageLimitMicros(
  workosId: string,
  limitMicros: bigint | null,
) {
  if (!workosId) {
    throw new Error("workosId is required to update the spend limit");
  }
  if (limitMicros !== null && limitMicros < 0n) {
    throw new Error("spend limit must be zero or a positive amount");
  }

  const db = await getDb();
  const result = await db
    .update(users)
    .set({
      monthlyOverageLimitMicros: limitMicros,
      updatedAt: new Date(),
    })
    .where(eq(users.workosId, workosId))
    .returning();

  return result[0] ?? null;
}

export async function setOverageSettlementInvoiceId(
  workosId: string,
  invoiceId: string | null,
) {
  if (!workosId) {
    throw new Error("workosId is required to update the settlement invoice");
  }

  const db = await getDb();
  const result = await db
    .update(users)
    .set({
      overageSettlementInvoiceId: invoiceId,
      updatedAt: new Date(),
    })
    .where(eq(users.workosId, workosId))
    .returning();

  return result[0] ?? null;
}

export async function clearOverageSettlementByInvoiceId(invoiceId: string) {
  if (!invoiceId) {
    return null;
  }

  const db = await getDb();
  const result = await db
    .update(users)
    .set({
      overageSettlementInvoiceId: null,
      updatedAt: new Date(),
    })
    .where(eq(users.overageSettlementInvoiceId, invoiceId))
    .returning();

  return result[0] ?? null;
}

export async function linkStripeCustomer(
  workosId: string,
  stripeCustomerId: string,
) {
  if (!workosId || !stripeCustomerId) {
    return null;
  }

  const existing = await getUserByWorkosId(workosId);
  if (!existing) {
    return null;
  }
  if (existing.stripeCustomerId === stripeCustomerId) {
    return existing;
  }

  return setUserStripeCustomerId(workosId, stripeCustomerId);
}

export async function updateUserProfile(data: {
  workosId: string;
  firstName: string;
  lastName: string;
  country: string;
}) {
  if (!data.workosId) {
    throw new Error("workosId is required to update profile");
  }

  const db = await getDb();
  const now = new Date();

  const result = await db
    .update(users)
    .set({
      firstName: data.firstName,
      lastName: data.lastName,
      country: data.country,
      updatedAt: now,
    })
    .where(eq(users.workosId, data.workosId))
    .returning();

  return result[0] ?? null;
}

export async function deleteUserData(
  workosId: string,
  stripeCustomerId: string | null,
): Promise<void> {
  if (!workosId || typeof workosId !== "string") {
    throw new Error("workosId is required to delete user data");
  }

  const db = await getDb();

  await db.transaction(async (tx) => {
    const userChats = await tx
      .select({ id: chats.id })
      .from(chats)
      .where(eq(chats.userId, workosId));
    const chatIds = userChats.map((chat) => chat.id);

    if (chatIds.length > 0) {
      await tx
        .delete(chatCompletions)
        .where(inArray(chatCompletions.chatId, chatIds));
    }

    await tx
      .delete(completionUsage)
      .where(eq(completionUsage.userId, workosId));
    await tx.delete(chats).where(eq(chats.userId, workosId));

    if (stripeCustomerId) {
      await tx
        .delete(creditLedger)
        .where(eq(creditLedger.stripeCustomerId, stripeCustomerId));
    }

    await tx.delete(users).where(eq(users.workosId, workosId));
  });
}
