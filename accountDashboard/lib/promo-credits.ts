import { sql } from "drizzle-orm";
import { getDb } from "@/lib/db";
import { creditLedger } from "@/lib/schema";
import { validateStripeCustomerId } from "@/lib/credits";
import { grantCredits, isPromoBucket, PROMO_BUCKET_PREFIX } from "@/lib/ledger";

const STRIPE_CREDIT_GRANT_ID_PATTERN = /^credgr_[A-Za-z0-9]{6,80}$/;

function validateCreditGrantId(id: string): void {
  if (!id || !STRIPE_CREDIT_GRANT_ID_PATTERN.test(id)) {
    throw new Error(`Invalid Stripe credit grant ID format: ${id}`);
  }
}

export function promoBucketId(creditGrantId: string): string {
  return `${PROMO_BUCKET_PREFIX}${creditGrantId}`;
}

export async function grantPromoCredits(params: {
  stripeCustomerId: string;
  creditGrantId: string;
  amountMicros: bigint;
  expiresAt: Date | null;
  metadata?: Record<string, unknown>;
}): Promise<{ inserted: boolean }> {
  validateStripeCustomerId(params.stripeCustomerId);
  validateCreditGrantId(params.creditGrantId);

  if (params.amountMicros <= 0n) {
    return { inserted: false };
  }

  return grantCredits({
    stripeCustomerId: params.stripeCustomerId,
    amountMicros: params.amountMicros,
    idempotencyKey: `promo_grant_${params.creditGrantId}`,
    bucket: promoBucketId(params.creditGrantId),
    cycleId: params.creditGrantId,
    expiresAt: params.expiresAt,
    metadata: {
      ...(params.metadata ?? {}),
      source: "promotional",
      credit_grant_id: params.creditGrantId,
    },
  });
}

export async function voidPromoGrant(params: {
  stripeCustomerId: string;
  creditGrantId: string;
  metadata?: Record<string, unknown>;
}): Promise<{ expiredMicros: bigint; applied: boolean }> {
  validateStripeCustomerId(params.stripeCustomerId);
  validateCreditGrantId(params.creditGrantId);

  const bucket = promoBucketId(params.creditGrantId);
  const idempotencyKey = `promo_void_${params.creditGrantId}`;
  const db = await getDb();

  return db.transaction(async (tx) => {
    const already = await tx
      .select({ id: creditLedger.id })
      .from(creditLedger)
      .where(
        sql`${creditLedger.stripeCustomerId} = ${params.stripeCustomerId} AND ${creditLedger.idempotencyKey} = ${idempotencyKey}`,
      );

    const locked = await tx
      .select({
        bucket: creditLedger.bucket,
        amountMicros: creditLedger.amountMicros,
      })
      .from(creditLedger)
      .where(
        sql`${creditLedger.stripeCustomerId} = ${params.stripeCustomerId} AND ${creditLedger.bucket} = ${bucket}`,
      )
      .for("update");

    if (already.length > 0) {
      return { expiredMicros: 0n, applied: false };
    }

    let net = 0n;
    for (const row of locked) {
      if (isPromoBucket(row.bucket)) {
        net += BigInt(row.amountMicros as string | number | bigint);
      }
    }

    if (net <= 0n) {
      return { expiredMicros: 0n, applied: false };
    }

    await tx.insert(creditLedger).values({
      stripeCustomerId: params.stripeCustomerId,
      entryType: "expire",
      amountMicros: -net,
      bucket,
      cycleId: params.creditGrantId,
      idempotencyKey,
      metadata: {
        ...(params.metadata ?? {}),
        source: "promo_voided",
        credit_grant_id: params.creditGrantId,
      },
    });

    return { expiredMicros: net, applied: true };
  });
}
