import { createHash } from "node:crypto";
import type Stripe from "stripe";
import { sql, desc } from "drizzle-orm";
import { getDb } from "@/lib/db";
import { antiFraud, creditLedger } from "@/lib/schema";
import { PLAN_BUCKET } from "@/lib/ledger";
import { getUserByWorkosId } from "@/lib/user";
import { getSubscriptionState } from "@/lib/subscription";
import { resolveCardFingerprint } from "@/lib/stripe-fingerprint";

export type IdentityInput = {
  cardFingerprint?: string | null;
  email?: string | null;
  fullName?: string | null;
};

export type FreePlanDecision = {
  blocked: boolean;
  granted: boolean;
  alreadyDecided: boolean;
  matchedHashes: string[];
};

export type FreePromoBlockState = {
  blocked: boolean;
  subscriptionId: string | null;
};

export function normalizeEmail(email: string): string {
  return email.trim().toLowerCase();
}

export function normalizeFullName(fullName: string): string {
  return fullName.toUpperCase().replace(/[^A-Z]/g, "");
}

export function sha256Hex(value: string): string {
  return createHash("sha256").update(value, "utf8").digest("hex");
}

export function computeIdentityHashes(identity: IdentityInput): string[] {
  const hashes = new Set<string>();

  const fingerprint = identity.cardFingerprint?.trim();
  if (fingerprint) {
    hashes.add(sha256Hex(fingerprint));
  }

  const email = identity.email ? normalizeEmail(identity.email) : "";
  if (email) {
    hashes.add(sha256Hex(email));
  }

  const fullName = identity.fullName
    ? normalizeFullName(identity.fullName)
    : "";
  if (fullName) {
    hashes.add(sha256Hex(fullName));
  }

  return [...hashes];
}

export async function recordIdentityHashes(hashes: string[]): Promise<void> {
  if (hashes.length === 0) {
    return;
  }
  const db = await getDb();
  await db
    .insert(antiFraud)
    .values(hashes.map((hash) => ({ hash })))
    .onConflictDoNothing({ target: antiFraud.hash });
}

export async function resolveCheckoutIdentity(params: {
  stripe: Stripe;
  customerId: string;
  subscription: Stripe.Subscription;
  invoice: Stripe.Invoice;
}): Promise<IdentityInput> {
  const { stripe, customerId, subscription, invoice } = params;

  let email: string | null = null;
  let fullName: string | null = null;
  let workosId: string | null = null;

  try {
    const customer = await stripe.customers.retrieve(customerId);
    if (!customer.deleted) {
      email = typeof customer.email === "string" ? customer.email : null;
      fullName = typeof customer.name === "string" ? customer.name : null;
      const rawWorkosId = customer.metadata?.workos_id;
      workosId =
        typeof rawWorkosId === "string" && rawWorkosId.length > 0
          ? rawWorkosId
          : null;
    }
  } catch (err) {
    console.error(
      `[anti-fraud] Failed to retrieve customer ${customerId}:`,
      err instanceof Error ? err.message : err,
    );
  }

  if (workosId) {
    const dbUser = await getUserByWorkosId(workosId);
    const dbName = [dbUser?.firstName, dbUser?.lastName]
      .filter((part): part is string => Boolean(part && part.trim()))
      .join(" ")
      .trim();
    if (dbName) {
      fullName = dbName;
    }
  }

  const cardFingerprint = await resolveCardFingerprint({
    stripe,
    subscription,
    invoice,
    customerId,
  });

  return { email, fullName, cardFingerprint };
}

export async function gateFreePlanGrant(params: {
  stripeCustomerId: string;
  invoiceId: string;
  subscriptionId: string;
  cycleId: string | null;
  grantMicros: bigint;
  planSlug: string;
  identity: IdentityInput;
}): Promise<FreePlanDecision> {
  const {
    stripeCustomerId,
    invoiceId,
    subscriptionId,
    cycleId,
    grantMicros,
    planSlug,
    identity,
  } = params;

  const hashes = computeIdentityHashes(identity);
  const db = await getDb();

  return db.transaction(async (tx) => {
    const claimed = await tx
      .insert(creditLedger)
      .values({
        stripeCustomerId,
        entryType: "adjustment",
        amountMicros: 0n,
        bucket: PLAN_BUCKET,
        cycleId,
        idempotencyKey: `free_fraud_decision_${invoiceId}`,
        metadata: {
          source: "free_fraud_decision",
          invoice_id: invoiceId,
          subscription_id: subscriptionId,
        },
      })
      .onConflictDoNothing({ target: creditLedger.idempotencyKey })
      .returning({ id: creditLedger.id });

    if (claimed.length === 0) {
      return {
        blocked: false,
        granted: false,
        alreadyDecided: true,
        matchedHashes: [],
      };
    }

    const insertedHashes =
      hashes.length > 0
        ? await tx
            .insert(antiFraud)
            .values(hashes.map((hash) => ({ hash })))
            .onConflictDoNothing({ target: antiFraud.hash })
            .returning({ hash: antiFraud.hash })
        : [];

    const insertedSet = new Set(insertedHashes.map((row) => row.hash));
    const matchedHashes = hashes.filter((hash) => !insertedSet.has(hash));
    const blocked = matchedHashes.length > 0;

    if (blocked) {
      await tx
        .insert(creditLedger)
        .values({
          stripeCustomerId,
          entryType: "adjustment",
          amountMicros: 0n,
          bucket: PLAN_BUCKET,
          cycleId,
          idempotencyKey: `free_promo_blocked_${invoiceId}`,
          metadata: {
            source: "free_promo_blocked",
            invoice_id: invoiceId,
            subscription_id: subscriptionId,
            plan_slug: planSlug,
          },
        })
        .onConflictDoNothing({ target: creditLedger.idempotencyKey });

      return {
        blocked: true,
        granted: false,
        alreadyDecided: false,
        matchedHashes,
      };
    }

    if (grantMicros > 0n) {
      await tx
        .insert(creditLedger)
        .values({
          stripeCustomerId,
          entryType: "grant",
          amountMicros: grantMicros,
          bucket: PLAN_BUCKET,
          cycleId,
          idempotencyKey: `grant_plan_credits_${invoiceId}`,
          metadata: { plan_slug: planSlug, source: "plan_grant" },
        })
        .onConflictDoNothing({ target: creditLedger.idempotencyKey });
    }

    return {
      blocked: false,
      granted: grantMicros > 0n,
      alreadyDecided: false,
      matchedHashes: [],
    };
  });
}

async function latestBlockSubscriptionId(
  stripeCustomerId: string,
): Promise<string | null> {
  const db = await getDb();
  const rows = await db
    .select({ metadata: creditLedger.metadata })
    .from(creditLedger)
    .where(
      sql`${creditLedger.stripeCustomerId} = ${stripeCustomerId} AND ${creditLedger.metadata} ->> 'source' = 'free_promo_blocked'`,
    )
    .orderBy(desc(creditLedger.id))
    .limit(1);

  if (rows.length === 0) {
    return null;
  }

  const subscriptionId = (rows[0].metadata as Record<string, unknown>)[
    "subscription_id"
  ];
  return typeof subscriptionId === "string" && subscriptionId.length > 0
    ? subscriptionId
    : null;
}

export async function resolveFreePromoBlock(
  stripeCustomerId: string | null,
): Promise<FreePromoBlockState> {
  if (!stripeCustomerId) {
    return { blocked: false, subscriptionId: null };
  }

  const subscriptionId = await latestBlockSubscriptionId(stripeCustomerId);
  if (!subscriptionId) {
    return { blocked: false, subscriptionId: null };
  }

  const subscription = await getSubscriptionState(stripeCustomerId);

  const blocked =
    subscription.planSlug === "free" &&
    subscription.subscriptionId === subscriptionId;

  return { blocked, subscriptionId };
}
