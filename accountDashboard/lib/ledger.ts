import { sql } from "drizzle-orm";
import { getDb } from "@/lib/db";
import { creditLedger } from "@/lib/schema";
import { computeBilledMicros } from "@/lib/pricing-markup";

export const MICROS_PER_USD = 1_000_000;

export type LedgerEntryType =
  "grant" | "debit" | "overage_debit" | "expire" | "adjustment" | "refund";

export function usdToMicros(usd: number): bigint {
  if (!Number.isFinite(usd)) {
    throw new Error("usd must be a finite number");
  }
  return BigInt(Math.round(usd * MICROS_PER_USD));
}

export function microsToUsd(micros: bigint): number {
  return Number(micros) / MICROS_PER_USD;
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
): Promise<bigint> {
  if (!stripeCustomerId) {
    return 0n;
  }
  const db = await getDb();
  const rows = await db
    .select({
      total: sql<string>`COALESCE(SUM(${creditLedger.amountMicros}), 0)`,
    })
    .from(creditLedger)
    .where(
      sql`${creditLedger.stripeCustomerId} = ${stripeCustomerId} AND ${creditLedger.entryType} <> 'overage_debit'`,
    );

  return BigInt(rows[0]?.total ?? "0");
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
  cycleId?: string | null;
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
      cycleId: params.cycleId ?? null,
      idempotencyKey,
      metadata: params.metadata ?? {},
    })
    .onConflictDoNothing({ target: creditLedger.idempotencyKey })
    .returning({ id: creditLedger.id });

  const didInsert = inserted.length > 0;
  logMutation(entryType, {
    customer: stripeCustomerId,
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
  cycleId?: string | null;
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
    cycleId: params.cycleId ?? null,
    metadata: params.metadata,
  });
}

export type DebitResult = {
  creditDebitMicros: bigint;
  overageMicros: bigint;
  overageBlockedMicros: bigint;
  balanceAfterMicros: bigint;
  applied: boolean;
};

export async function debitUsage(params: {
  stripeCustomerId: string;
  rawMicros: bigint;
  creditMarkup: number;
  overageMarkup: number;
  idempotencyKey: string;
  overagesEnabled: boolean;
  overageLimitMicros?: bigint | null;
  cycleId?: string | null;
  metadata?: Record<string, unknown>;
}): Promise<DebitResult> {
  const {
    stripeCustomerId,
    rawMicros,
    creditMarkup,
    overageMarkup,
    idempotencyKey,
    overagesEnabled,
  } = params;

  if (!stripeCustomerId) {
    throw new Error("stripeCustomerId is required to debit usage");
  }
  if (!idempotencyKey) {
    throw new Error("idempotencyKey is required to debit usage");
  }

  const overageLimitMicros = params.overageLimitMicros ?? null;
  const cycleId = params.cycleId ?? null;
  const debitKey = `debit_${idempotencyKey}`;
  const overageKey = `overage_${idempotencyKey}`;
  const db = await getDb();

  return db.transaction(async (tx) => {
    const locked = await tx
      .select({
        entryType: creditLedger.entryType,
        amountMicros: creditLedger.amountMicros,
        cycleId: creditLedger.cycleId,
        idempotencyKey: creditLedger.idempotencyKey,
      })
      .from(creditLedger)
      .where(sql`${creditLedger.stripeCustomerId} = ${stripeCustomerId}`)
      .for("update");

    const existing = locked.filter(
      (row) =>
        row.idempotencyKey === debitKey || row.idempotencyKey === overageKey,
    );
    if (existing.length > 0) {
      return replaySplit(existing, spendableBalance(locked));
    }

    const balanceMicros = spendableBalance(locked);

    const { creditPortionMicros, overagePortionMicros } = computeBilledMicros({
      rawMicros: rawMicros > 0n ? rawMicros : 0n,
      balanceMicros,
      creditMarkup,
      overageMarkup,
      overagesEnabled,
    });
    const creditDebit = creditPortionMicros;

    let overage = overagePortionMicros;
    let overageBlocked = 0n;
    if (overage > 0n && overageLimitMicros !== null) {
      const alreadyOveraged = cycleOverage(locked, cycleId);
      const headroom =
        overageLimitMicros > alreadyOveraged
          ? overageLimitMicros - alreadyOveraged
          : 0n;
      if (overage > headroom) {
        overageBlocked = overage - headroom;
        overage = headroom;
      }
    }

    let conflicted = false;
    if (creditDebit > 0n) {
      const ins = await tx
        .insert(creditLedger)
        .values({
          stripeCustomerId,
          entryType: "debit",
          amountMicros: -creditDebit,
          cycleId,
          idempotencyKey: debitKey,
          metadata: params.metadata ?? {},
        })
        .onConflictDoNothing({ target: creditLedger.idempotencyKey })
        .returning({ id: creditLedger.id });
      if (ins.length === 0) conflicted = true;
    }
    if (overage > 0n) {
      const ins = await tx
        .insert(creditLedger)
        .values({
          stripeCustomerId,
          entryType: "overage_debit",
          amountMicros: -overage,
          cycleId,
          idempotencyKey: overageKey,
          metadata: params.metadata ?? {},
        })
        .onConflictDoNothing({ target: creditLedger.idempotencyKey })
        .returning({ id: creditLedger.id });
      if (ins.length === 0) conflicted = true;
    }

    if (conflicted) {
      const committed = await tx
        .select({
          entryType: creditLedger.entryType,
          amountMicros: creditLedger.amountMicros,
        })
        .from(creditLedger)
        .where(
          sql`${creditLedger.stripeCustomerId} = ${stripeCustomerId} AND ${creditLedger.idempotencyKey} IN (${debitKey}, ${overageKey})`,
        );
      return replaySplit(committed, balanceMicros);
    }

    logMutation("debit_usage", {
      customer: stripeCustomerId,
      idempotencyKey,
      rawMicros: (rawMicros > 0n ? rawMicros : 0n).toString(),
      creditDebitMicros: creditDebit.toString(),
      overageMicros: overage.toString(),
      overageBlockedMicros: overageBlocked.toString(),
      balanceBeforeMicros: balanceMicros.toString(),
      overagesEnabled,
    });

    return {
      creditDebitMicros: creditDebit,
      overageMicros: overage,
      overageBlockedMicros: overageBlocked,
      balanceAfterMicros: balanceMicros - creditDebit,
      applied: true,
    };
  });
}

function spendableBalance(
  rows: Array<{ entryType: string; amountMicros: unknown }>,
): bigint {
  return rows.reduce(
    (sum, row) =>
      row.entryType === "overage_debit"
        ? sum
        : sum + BigInt(row.amountMicros as string | number | bigint),
    0n,
  );
}

function cycleOverage(
  rows: Array<{ entryType: string; amountMicros: unknown; cycleId: unknown }>,
  cycleId: string | null,
): bigint {
  return rows.reduce((sum, row) => {
    if (row.entryType !== "overage_debit") {
      return sum;
    }
    if ((row.cycleId ?? null) !== cycleId) {
      return sum;
    }
    return sum - BigInt(row.amountMicros as string | number | bigint);
  }, 0n);
}

function replaySplit(
  entries: Array<{ entryType: string; amountMicros: unknown }>,
  balanceAfterMicros: bigint,
): DebitResult {
  let credit = 0n;
  let overage = 0n;
  for (const row of entries) {
    const amount = BigInt(row.amountMicros as string | number | bigint);
    if (row.entryType === "overage_debit") {
      overage += -amount;
    } else {
      credit += -amount;
    }
  }
  return {
    creditDebitMicros: credit,
    overageMicros: overage,
    overageBlockedMicros: 0n,
    balanceAfterMicros,
    applied: false,
  };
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
    const locked = await tx
      .select({
        entryType: creditLedger.entryType,
        amountMicros: creditLedger.amountMicros,
      })
      .from(creditLedger)
      .where(sql`${creditLedger.stripeCustomerId} = ${stripeCustomerId}`)
      .for("update");

    if (already.length > 0) {
      return { expiredMicros: 0n, applied: false };
    }

    const balanceMicros = locked.reduce(
      (sum, row) =>
        row.entryType === "overage_debit"
          ? sum
          : sum + BigInt(row.amountMicros),
      0n,
    );
    if (balanceMicros <= 0n) {
      return { expiredMicros: 0n, applied: false };
    }

    await tx.insert(creditLedger).values({
      stripeCustomerId,
      entryType: "expire",
      amountMicros: -balanceMicros,
      cycleId: params.cycleId ?? null,
      idempotencyKey,
      metadata: params.metadata ?? {},
    });

    logMutation("expire", {
      customer: stripeCustomerId,
      idempotencyKey,
      expiredMicros: balanceMicros.toString(),
    });

    return { expiredMicros: balanceMicros, applied: true };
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
    const locked = await tx
      .select({
        entryType: creditLedger.entryType,
        amountMicros: creditLedger.amountMicros,
        idempotencyKey: creditLedger.idempotencyKey,
      })
      .from(creditLedger)
      .where(sql`${creditLedger.stripeCustomerId} = ${stripeCustomerId}`)
      .for("update");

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
    const balanceMicros = spendableBalance(locked);

    let expiredMicros = 0n;
    if (!alreadyExpired && balanceMicros > 0n) {
      const ins = await tx
        .insert(creditLedger)
        .values({
          stripeCustomerId,
          entryType: "expire",
          amountMicros: -balanceMicros,
          cycleId: params.cycleId ?? null,
          idempotencyKey: expireIdempotencyKey,
          metadata: params.expireMetadata ?? {},
        })
        .onConflictDoNothing({ target: creditLedger.idempotencyKey })
        .returning({ id: creditLedger.id });
      if (ins.length > 0) {
        expiredMicros = balanceMicros;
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

export async function getOverageTotalMicros(
  stripeCustomerId: string,
  cycleId?: string | null,
): Promise<bigint> {
  if (!stripeCustomerId) {
    return 0n;
  }
  const db = await getDb();
  const where = cycleId
    ? sql`${creditLedger.stripeCustomerId} = ${stripeCustomerId} AND ${creditLedger.entryType} = 'overage_debit' AND ${creditLedger.cycleId} = ${cycleId}`
    : sql`${creditLedger.stripeCustomerId} = ${stripeCustomerId} AND ${creditLedger.entryType} = 'overage_debit'`;

  const rows = await db
    .select({
      total: sql<string>`COALESCE(SUM(${creditLedger.amountMicros}), 0)`,
    })
    .from(creditLedger)
    .where(where);

  return -BigInt(rows[0]?.total ?? "0");
}
