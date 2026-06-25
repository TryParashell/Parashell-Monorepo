import { getDb } from "@/lib/db";
import { users } from "@/lib/schema";
import { eq } from "drizzle-orm";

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
  const now = new Date();

  const result = await db
    .insert(users)
    .values({
      id: crypto.randomUUID(),
      workosId: workosUser.id,
      email: workosUser.email,
      firstName: workosUser.firstName,
      lastName: workosUser.lastName,
      profilePictureUrl: workosUser.profilePictureUrl,
      createdAt: now,
      updatedAt: now,
    })
    .onConflictDoUpdate({
      target: users.workosId,
      set: {
        email: workosUser.email,
        firstName: workosUser.firstName,
        lastName: workosUser.lastName,
        profilePictureUrl: workosUser.profilePictureUrl,
        updatedAt: now,
      },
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
  const result = await db
    .update(users)
    .set({
      title: data.title,
      firstName: data.firstName,
      lastName: data.lastName,
      country: data.country,
      updatedAt: new Date(),
    })
    .where(eq(users.workosId, data.workosId))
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
