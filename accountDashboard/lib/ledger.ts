import { sql } from "drizzle-orm";
import { getDb } from "@/lib/db";
import { creditLedger } from "@/lib/schema";
import { computeBilledMicros, MICROS_PER_USD } from "@/lib/pricing-markup";

export { MICROS_PER_USD };

export const PLAN_BUCKET = "plan";
export const PROMO_BUCKET_PREFIX = "promo:";
export const PAID_BUCKET_PREFIX = "paid:";

export type LedgerEntryType =
  "grant" | "debit" | "expire" | "adjustment" | "refund";

export type BucketRow = {
  bucket: string | null;
  entryType: string;
  amountMicros: bigint;
  expiresAt: Date | null;
};

export type BucketState = {
  bucket: string;
  net: bigint;
  expiresAt: Date | null;
};

export type DebitAllocation = {
  bucket: string;
  amountMicros: bigint;
};

export function usdToMicros(usd: number): bigint {
  if (!Number.isFinite(usd)) {
    throw new Error("usd must be a finite number");
  }
  return BigInt(Math.round(usd * MICROS_PER_USD));
}

export function microsToUsd(micros: bigint): number {
  return Number(micros) / MICROS_PER_USD;
}

export function isPromoBucket(bucket: string | null): boolean {
  return typeof bucket === "string" && bucket.startsWith(PROMO_BUCKET_PREFIX);
}

export function isPaidBucket(bucket: string | null): boolean {
  return typeof bucket === "string" && bucket.startsWith(PAID_BUCKET_PREFIX);
}

export function isManagedBucket(bucket: string | null): boolean {
  return isPromoBucket(bucket) || isPaidBucket(bucket);
}

function toBigInt(value: unknown): bigint {
  return BigInt(value as string | number | bigint);
}

export function summarizeBuckets(rows: BucketRow[]): {
  planNet: bigint;
  managed: BucketState[];
} {
  let planNet = 0n;
  const managed = new Map<string, BucketState>();

  for (const row of rows) {
    const amount = toBigInt(row.amountMicros);
    if (isManagedBucket(row.bucket)) {
      const bucket = row.bucket as string;
      const current = managed.get(bucket) ?? {
        bucket,
        net: 0n,
        expiresAt: null,
      };
      current.net += amount;
      if (row.entryType === "grant" && row.expiresAt) {
        current.expiresAt = row.expiresAt;
      }
      managed.set(bucket, current);
    } else {
      planNet += amount;
    }
  }

  return { planNet, managed: [...managed.values()] };
}

function lotIsSpendable(state: BucketState, now: Date): boolean {
  if (state.net <= 0n) {
    return false;
  }
  if (state.expiresAt && state.expiresAt.getTime() <= now.getTime()) {
    return false;
  }
  return true;
}

function sortByExpirySoonestFirst(states: BucketState[]): BucketState[] {
  return [...states].sort((a, b) => {
    const aExpiry = a.expiresAt
      ? a.expiresAt.getTime()
      : Number.POSITIVE_INFINITY;
    const bExpiry = b.expiresAt
      ? b.expiresAt.getTime()
      : Number.POSITIVE_INFINITY;
    if (aExpiry !== bExpiry) {
      return aExpiry - bExpiry;
    }
    if (a.bucket < b.bucket) return -1;
    if (a.bucket > b.bucket) return 1;
    return 0;
  });
}

export function computeSpendableMicros(rows: BucketRow[], now: Date): bigint {
  const { planNet, managed } = summarizeBuckets(rows);
  let total = planNet > 0n ? planNet : 0n;
  for (const state of managed) {
    if (lotIsSpendable(state, now)) {
      total += state.net;
    }
  }
  return total;
}

export function planNetMicros(rows: BucketRow[]): bigint {
  return summarizeBuckets(rows).planNet;
}

export function allocatePromoFirst(params: {
  rows: BucketRow[];
  creditPortionMicros: bigint;
  now: Date;
}): DebitAllocation[] {
  const { rows, creditPortionMicros, now } = params;
  if (creditPortionMicros <= 0n) {
    return [];
  }

  const { planNet, managed } = summarizeBuckets(rows);
  const spendableLots = sortByExpirySoonestFirst(
    managed.filter((state) => lotIsSpendable(state, now)),
  );

  const allocations: DebitAllocation[] = [];
  let remaining = creditPortionMicros;

  for (const state of spendableLots) {
    if (remaining <= 0n) {
      break;
    }
    const take = state.net < remaining ? state.net : remaining;
    if (take > 0n) {
      allocations.push({ bucket: state.bucket, amountMicros: take });
      remaining -= take;
    }
  }

  if (remaining > 0n) {
    const planPool = planNet > 0n ? planNet : 0n;
    const take = planPool < remaining ? planPool : remaining;
    if (take > 0n) {
      allocations.push({ bucket: PLAN_BUCKET, amountMicros: take });
      remaining -= take;
    }
  }

  return allocations;
}

function logMutation(
  action: string,
  fields: Record<string, string | number | boolean | null>,
): void {
  const parts = Object.entries(fields).map(([k, v]) => `${k}=${v}`);
  console.log(`[ledger] ${action} ${parts.join(" ")}`);
}

export async function getLedgerBalanceMicros(
  stripeCustomerId: string,
  now: Date = new Date(),
): Promise<bigint> {
  if (!stripeCustomerId) {
    return 0n;
  }
  const db = await getDb();
  const rows = await db
    .select({
      bucket: creditLedger.bucket,
      entryType: creditLedger.entryType,
      amountMicros: creditLedger.amountMicros,
      expiresAt: creditLedger.expiresAt,
    })
    .from(creditLedger)
    .where(sql`${creditLedger.stripeCustomerId} = ${stripeCustomerId}`);

  return computeSpendableMicros(rows, now);
}

export async function getLedgerBalanceUsd(
  stripeCustomerId: string,
): Promise<number> {
  return microsToUsd(await getLedgerBalanceMicros(stripeCustomerId));
}

export async function appendEntry(params: {
  stripeCustomerId: string;
  entryType: LedgerEntryType;
  signedAmountMicros: bigint;
  idempotencyKey: string;
  bucket?: string;
  cycleId?: string | null;
  expiresAt?: Date | null;
  metadata?: Record<string, unknown>;
}): Promise<{ inserted: boolean }> {
  const { stripeCustomerId, entryType, signedAmountMicros, idempotencyKey } =
    params;

  if (!stripeCustomerId) {
    throw new Error("stripeCustomerId is required for a ledger entry");
  }
  if (!idempotencyKey) {
    throw new Error("idempotencyKey is required for a ledger entry");
  }

  const db = await getDb();
  const inserted = await db
    .insert(creditLedger)
    .values({
      stripeCustomerId,
      entryType,
      amountMicros: signedAmountMicros,
      bucket: params.bucket ?? PLAN_BUCKET,
      cycleId: params.cycleId ?? null,
      expiresAt: params.expiresAt ?? null,
      idempotencyKey,
      metadata: params.metadata ?? {},
    })
    .onConflictDoNothing({ target: creditLedger.idempotencyKey })
    .returning({ id: creditLedger.id });

  const didInsert = inserted.length > 0;
  logMutation(entryType, {
    customer: stripeCustomerId,
    bucket: params.bucket ?? PLAN_BUCKET,
    amountMicros: signedAmountMicros.toString(),
    idempotencyKey,
    cycleId: params.cycleId ?? null,
    inserted: didInsert,
  });
  return { inserted: didInsert };
}

export async function grantCredits(params: {
  stripeCustomerId: string;
  amountMicros: bigint;
  idempotencyKey: string;
  bucket?: string;
  cycleId?: string | null;
  expiresAt?: Date | null;
  metadata?: Record<string, unknown>;
}): Promise<{ inserted: boolean }> {
  if (params.amountMicros <= 0n) {
    return { inserted: false };
  }
  return appendEntry({
    stripeCustomerId: params.stripeCustomerId,
    entryType: "grant",
    signedAmountMicros: params.amountMicros,
    idempotencyKey: params.idempotencyKey,
    bucket: params.bucket ?? PLAN_BUCKET,
    cycleId: params.cycleId ?? null,
    expiresAt: params.expiresAt ?? null,
    metadata: params.metadata,
  });
}

export type DebitResult = {
  creditDebitMicros: bigint;
  balanceAfterMicros: bigint;
  applied: boolean;
};

type LockedRow = BucketRow & { idempotencyKey: string };

function debitKeysFor(idempotencyKey: string): {
  legacyKey: string;
  prefix: string;
} {
  const legacyKey = `debit_${idempotencyKey}`;
  return { legacyKey, prefix: `${legacyKey}:` };
}

function matchesDebit(
  row: { idempotencyKey: string },
  idempotencyKey: string,
): boolean {
  const { legacyKey, prefix } = debitKeysFor(idempotencyKey);
  return (
    row.idempotencyKey === legacyKey || row.idempotencyKey.startsWith(prefix)
  );
}

function replayDebit(
  entries: Array<{ amountMicros: unknown }>,
  balanceAfterMicros: bigint,
): DebitResult {
  let credit = 0n;
  for (const row of entries) {
    credit += -toBigInt(row.amountMicros);
  }
  return {
    creditDebitMicros: credit,
    balanceAfterMicros,
    applied: false,
  };
}

export async function debitUsage(params: {
  stripeCustomerId: string;
  rawMicros: bigint;
  creditMarkup: number;
  idempotencyKey: string;
  cycleId?: string | null;
  now?: Date;
  metadata?: Record<string, unknown>;
}): Promise<DebitResult> {
  const { stripeCustomerId, rawMicros, creditMarkup, idempotencyKey } = params;

  if (!stripeCustomerId) {
    throw new Error("stripeCustomerId is required to debit usage");
  }
  if (!idempotencyKey) {
    throw new Error("idempotencyKey is required to debit usage");
  }

  const now = params.now ?? new Date();
  const cycleId = params.cycleId ?? null;
  const db = await getDb();

  return db.transaction(async (tx) => {
    const locked = (await tx
      .select({
        bucket: creditLedger.bucket,
        entryType: creditLedger.entryType,
        amountMicros: creditLedger.amountMicros,
        expiresAt: creditLedger.expiresAt,
        idempotencyKey: creditLedger.idempotencyKey,
      })
      .from(creditLedger)
      .where(sql`${creditLedger.stripeCustomerId} = ${stripeCustomerId}`)
      .for("update")) as LockedRow[];

    const spendableBefore = computeSpendableMicros(locked, now);

    const existing = locked.filter((row) => matchesDebit(row, idempotencyKey));
    if (existing.length > 0) {
      return replayDebit(existing, spendableBefore);
    }

    const { creditPortionMicros } = computeBilledMicros({
      rawMicros: rawMicros > 0n ? rawMicros : 0n,
      balanceMicros: spendableBefore,
      creditMarkup,
    });

    if (creditPortionMicros <= 0n) {
      return {
        creditDebitMicros: 0n,
        balanceAfterMicros: spendableBefore,
        applied: true,
      };
    }

    const allocations = allocatePromoFirst({
      rows: locked,
      creditPortionMicros,
      now,
    });

    let conflicted = false;
    for (const allocation of allocations) {
      const ins = await tx
        .insert(creditLedger)
        .values({
          stripeCustomerId,
          entryType: "debit",
          amountMicros: -allocation.amountMicros,
          bucket: allocation.bucket,
          cycleId,
          idempotencyKey: `debit_${idempotencyKey}:${allocation.bucket}`,
          metadata: { ...(params.metadata ?? {}), bucket: allocation.bucket },
        })
        .onConflictDoNothing({ target: creditLedger.idempotencyKey })
        .returning({ id: creditLedger.id });
      if (ins.length === 0) {
        conflicted = true;
      }
    }

    if (conflicted) {
      const committed = (await tx
        .select({
          amountMicros: creditLedger.amountMicros,
          idempotencyKey: creditLedger.idempotencyKey,
        })
        .from(creditLedger)
        .where(
          sql`${creditLedger.stripeCustomerId} = ${stripeCustomerId}`,
        )) as Array<{ amountMicros: unknown; idempotencyKey: string }>;
      const replay = committed.filter((row) =>
        matchesDebit(row, idempotencyKey),
      );
      return replayDebit(replay, spendableBefore);
    }

    logMutation("debit_usage", {
      customer: stripeCustomerId,
      idempotencyKey,
      rawMicros: (rawMicros > 0n ? rawMicros : 0n).toString(),
      creditDebitMicros: creditPortionMicros.toString(),
      balanceBeforeMicros: spendableBefore.toString(),
      buckets: allocations.map((a) => a.bucket).join(",") || "none",
    });

    return {
      creditDebitMicros: creditPortionMicros,
      balanceAfterMicros: spendableBefore - creditPortionMicros,
      applied: true,
    };
  });
}

export async function expireBalance(params: {
  stripeCustomerId: string;
  idempotencyKey: string;
  cycleId?: string | null;
  metadata?: Record<string, unknown>;
}): Promise<{ expiredMicros: bigint; applied: boolean }> {
  const { stripeCustomerId, idempotencyKey } = params;
  if (!stripeCustomerId) {
    throw new Error("stripeCustomerId is required to expire balance");
  }
  if (!idempotencyKey) {
    throw new Error("idempotencyKey is required to expire balance");
  }

  const db = await getDb();
  return db.transaction(async (tx) => {
    const already = await tx
      .select({ id: creditLedger.id })
      .from(creditLedger)
      .where(
        sql`${creditLedger.stripeCustomerId} = ${stripeCustomerId} AND ${creditLedger.idempotencyKey} = ${idempotencyKey}`,
      );
    const locked = (await tx
      .select({
        bucket: creditLedger.bucket,
        entryType: creditLedger.entryType,
        amountMicros: creditLedger.amountMicros,
        expiresAt: creditLedger.expiresAt,
      })
      .from(creditLedger)
      .where(sql`${creditLedger.stripeCustomerId} = ${stripeCustomerId}`)
      .for("update")) as BucketRow[];

    if (already.length > 0) {
      return { expiredMicros: 0n, applied: false };
    }

    const planMicros = planNetMicros(locked);
    if (planMicros <= 0n) {
      return { expiredMicros: 0n, applied: false };
    }

    await tx.insert(creditLedger).values({
      stripeCustomerId,
      entryType: "expire",
      amountMicros: -planMicros,
      bucket: PLAN_BUCKET,
      cycleId: params.cycleId ?? null,
      idempotencyKey,
      metadata: params.metadata ?? {},
    });

    logMutation("expire", {
      customer: stripeCustomerId,
      idempotencyKey,
      expiredMicros: planMicros.toString(),
    });

    return { expiredMicros: planMicros, applied: true };
  });
}

export async function renewCycle(params: {
  stripeCustomerId: string;
  grantMicros: bigint;
  expireIdempotencyKey: string;
  grantIdempotencyKey: string;
  cycleId?: string | null;
  expireMetadata?: Record<string, unknown>;
  grantMetadata?: Record<string, unknown>;
}): Promise<{ expiredMicros: bigint; grantedMicros: bigint }> {
  const {
    stripeCustomerId,
    grantMicros,
    expireIdempotencyKey,
    grantIdempotencyKey,
  } = params;
  if (!stripeCustomerId) {
    throw new Error("stripeCustomerId is required to renew a cycle");
  }
  if (!expireIdempotencyKey || !grantIdempotencyKey) {
    throw new Error("expire and grant idempotency keys are required");
  }

  const db = await getDb();
  return db.transaction(async (tx) => {
    const locked = (await tx
      .select({
        bucket: creditLedger.bucket,
        entryType: creditLedger.entryType,
        amountMicros: creditLedger.amountMicros,
        expiresAt: creditLedger.expiresAt,
        idempotencyKey: creditLedger.idempotencyKey,
      })
      .from(creditLedger)
      .where(sql`${creditLedger.stripeCustomerId} = ${stripeCustomerId}`)
      .for("update")) as LockedRow[];

    const alreadyGranted = locked.some(
      (row) => row.idempotencyKey === grantIdempotencyKey,
    );
    if (alreadyGranted) {
      logMutation("renew_cycle", {
        customer: stripeCustomerId,
        expireIdempotencyKey,
        grantIdempotencyKey,
        cycleId: params.cycleId ?? null,
        replay: true,
      });
      return { expiredMicros: 0n, grantedMicros: 0n };
    }

    const alreadyExpired = locked.some(
      (row) => row.idempotencyKey === expireIdempotencyKey,
    );
    const planMicros = planNetMicros(locked);

    let expiredMicros = 0n;
    if (!alreadyExpired && planMicros > 0n) {
      const ins = await tx
        .insert(creditLedger)
        .values({
          stripeCustomerId,
          entryType: "expire",
          amountMicros: -planMicros,
          bucket: PLAN_BUCKET,
          cycleId: params.cycleId ?? null,
          idempotencyKey: expireIdempotencyKey,
          metadata: params.expireMetadata ?? {},
        })
        .onConflictDoNothing({ target: creditLedger.idempotencyKey })
        .returning({ id: creditLedger.id });
      if (ins.length > 0) {
        expiredMicros = planMicros;
      }
    }

    let grantedMicros = 0n;
    if (grantMicros > 0n) {
      const ins = await tx
        .insert(creditLedger)
        .values({
          stripeCustomerId,
          entryType: "grant",
          amountMicros: grantMicros,
          bucket: PLAN_BUCKET,
          cycleId: params.cycleId ?? null,
          idempotencyKey: grantIdempotencyKey,
          metadata: params.grantMetadata ?? {},
        })
        .onConflictDoNothing({ target: creditLedger.idempotencyKey })
        .returning({ id: creditLedger.id });
      if (ins.length > 0) {
        grantedMicros = grantMicros;
      }
    }

    logMutation("renew_cycle", {
      customer: stripeCustomerId,
      expireIdempotencyKey,
      grantIdempotencyKey,
      cycleId: params.cycleId ?? null,
      expiredMicros: expiredMicros.toString(),
      grantedMicros: grantedMicros.toString(),
    });

    return { expiredMicros, grantedMicros };
  });
}
