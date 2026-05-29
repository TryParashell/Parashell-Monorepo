import { getDb } from "@/lib/db";
import { users } from "@/lib/schema";
import { eq } from "drizzle-orm";
import { countryCodeFromLocale } from "@/lib/countries";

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

export async function createUser(data: {
  workosId: string;
  email: string;
  firstName: string | null;
  lastName: string | null;
  profilePictureUrl: string | null;
  country: string | null;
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
      country: data.country,
      planName: "free",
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
  locale?: string | null;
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
    country: countryCodeFromLocale(workosUser.locale ?? null),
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

export async function updateUserSubscription(data: {
  stripeCustomerId: string;
  subscriptionId: string | null;
  subscriptionStatus: string | null;
  planName: string;
  currentPeriodEnd: Date | null;
}) {
  if (!data.stripeCustomerId) {
    throw new Error("stripeCustomerId is required to update subscription");
  }

  const db = await getDb();
  const result = await db
    .update(users)
    .set({
      subscriptionId: data.subscriptionId,
      subscriptionStatus: data.subscriptionStatus,
      planName: data.planName,
      currentPeriodEnd: data.currentPeriodEnd,
      updatedAt: new Date(),
    })
    .where(eq(users.stripeCustomerId, data.stripeCustomerId))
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
