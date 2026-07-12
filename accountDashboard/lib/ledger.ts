import { sql } from "drizzle-orm";
import { getDb } from "@/lib/db";
import { creditLedger } from "@/lib/schema";
import { computeBilledMicros } from "@/lib/pricing-markup";

export const MICROS_PER_USD = 1_000_000;

export type LedgerEntryType =
  | "grant"
  | "debit"
  | "overage_debit"
  | "expire"
  | "adjustment"
  | "refund";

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

/**
 * Authoritative spendable balance for a customer: the signed sum of every
 * credit-affecting entry. Grants and refunds are positive; debits and
 * expiries are negative. `overage_debit` entries are excluded — overage is
 * billed separately through Stripe and must never drive the internal balance
 * negative (the balance floor is zero). The ledger is append-only, so the
 * balance is always derived, never stored.
 */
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

/**
 * Append a signed entry. Idempotent: a repeated idempotencyKey is a no-op and
 * returns the balance unchanged. `signedAmountMicros` must already carry the
 * correct sign for the entry type (negative for debit/expire).
 */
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

/** Grant plan credits (positive). Idempotent per idempotencyKey. */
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
  /** Micro-USD actually drawn from the credit balance (never exceeds balance). */
  creditDebitMicros: bigint;
  /** Micro-USD that fell beyond the balance (only > 0 when overages allowed). */
  overageMicros: bigint;
  /** Balance after this debit, in micro-USD. */
  balanceAfterMicros: bigint;
  /** True when this call performed the write (false on idempotent replay). */
  applied: boolean;
};

/**
 * Atomically price and debit a raw usage cost against the credit balance.
 *
 * Correctness under concurrency: the customer's ledger rows are locked
 * (`FOR UPDATE`) inside a transaction, and BOTH the idempotency replay check
 * and the markup split are computed from that locked snapshot. The lock
 * serializes concurrent debits, so a same-key retry that raced past the first
 * call sees the first call's committed entries once it acquires the lock and
 * replays their split instead of double-charging or erroring.
 *
 * Pricing must happen under the lock: if a concurrent debit drained the
 * balance since the caller last observed it, the portion that spills past the
 * (now smaller) balance must re-price at the overage markup rather than being
 * recorded at the cheaper credit rate.
 *
 * The inserts are additionally guarded by `onConflictDoNothing` on the unique
 * `idempotency_key`; if a conflict is nonetheless observed the split is
 * re-read from the committed rows so the caller always gets the stored values.
 *
 * When `overagesEnabled` is false the credit debit is clamped to the available
 * balance (hard cap — the caller decides whether to also block). When true,
 * anything beyond the balance is recorded as an `overage_debit` (which drives
 * Stripe metering) and does not drive the internal balance negative.
 */
export async function debitUsage(params: {
  stripeCustomerId: string;
  rawMicros: bigint;
  creditMarkup: number;
  overageMarkup: number;
  idempotencyKey: string;
  overagesEnabled: boolean;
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

  const debitKey = `debit_${idempotencyKey}`;
  const overageKey = `overage_${idempotencyKey}`;
  const db = await getDb();

  return db.transaction(async (tx) => {
    // Lock this customer's rows so concurrent debits serialize on the balance.
    // The locked snapshot is the single source of truth for BOTH the replay
    // check and the balance: reading them together (after the lock) closes the
    // race where a same-key retry passed a pre-lock existence check and then
    // hit the unique constraint after the first call committed.
    const locked = await tx
      .select({
        entryType: creditLedger.entryType,
        amountMicros: creditLedger.amountMicros,
        idempotencyKey: creditLedger.idempotencyKey,
      })
      .from(creditLedger)
      .where(sql`${creditLedger.stripeCustomerId} = ${stripeCustomerId}`)
      .for("update");

    // Idempotent replay: if this usage was already recorded (visible now that
    // we hold the lock), return its stored split without writing again.
    const existing = locked.filter(
      (row) =>
        row.idempotencyKey === debitKey || row.idempotencyKey === overageKey,
    );
    if (existing.length > 0) {
      return replaySplit(existing, spendableBalance(locked));
    }

    const balanceMicros = spendableBalance(locked);

    // Price against the LOCKED balance so the credit/overage split reflects
    // the true balance at write time, not a stale pre-lock read.
    const { creditPortionMicros, overagePortionMicros } = computeBilledMicros({
      rawMicros: rawMicros > 0n ? rawMicros : 0n,
      balanceMicros,
      creditMarkup,
      overageMarkup,
      overagesEnabled,
    });
    const creditDebit = creditPortionMicros;
    const overage = overagePortionMicros;

    let conflicted = false;
    if (creditDebit > 0n) {
      const ins = await tx
        .insert(creditLedger)
        .values({
          stripeCustomerId,
          entryType: "debit",
          amountMicros: -creditDebit,
          cycleId: params.cycleId ?? null,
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
          cycleId: params.cycleId ?? null,
          idempotencyKey: overageKey,
          metadata: params.metadata ?? {},
        })
        .onConflictDoNothing({ target: creditLedger.idempotencyKey })
        .returning({ id: creditLedger.id });
      if (ins.length === 0) conflicted = true;
    }

    // Belt-and-suspenders: if a racing writer committed the same key between
    // our lock read and our insert, replay the committed split instead of
    // returning this call's (unwritten) numbers.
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
      balanceBeforeMicros: balanceMicros.toString(),
      overagesEnabled,
    });

    return {
      creditDebitMicros: creditDebit,
      overageMicros: overage,
      balanceAfterMicros: balanceMicros - creditDebit,
      applied: true,
    };
  });
}

/**
 * Spendable balance from a set of ledger rows: sum of every entry except
 * `overage_debit` (overage is billed via Stripe and never drives the internal
 * balance negative).
 */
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

/** Reconstruct a DebitResult from already-recorded debit/overage entries. */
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
    balanceAfterMicros,
    applied: false,
  };
}

/**
 * Expire the remaining balance for a customer at cycle end (rollover off).
 * Writes a single negative entry equal to the current positive balance.
 * Idempotent per idempotencyKey (typically the cycle id).
 */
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

/**
 * Atomically end the previous cycle and grant the new one in a SINGLE
 * transaction: expire whatever balance is left (rollover off) and grant the new
 * allotment together. Because both entries commit atomically, a concurrent
 * debit's snapshot sees either the OLD balance (renewal not yet committed) or
 * the fully-renewed balance (expire + grant both visible) — never the
 * zero-balance intermediate that existed when expire committed before grant.
 * That closes the renewal window where in-cycle usage was mispriced as overage
 * or hard-blocked for non-overage plans.
 *
 * Both writes are individually idempotent (unique `idempotency_key` +
 * `onConflictDoNothing`), so a webhook replay never double-expires or
 * double-grants; the `expire` amount is derived from the locked balance.
 *
 * Replay is gated on the GRANT marker, not the expire marker: a renewal with no
 * leftover balance writes no `expire` row, so keying idempotency on the expire
 * marker would let a retry (which now sees the just-granted balance) expire the
 * fresh grant and leave the cycle at zero. The grant is always written on a
 * paid renewal, so its presence is the reliable "already ran" signal.
 */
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
    // Lock the customer's rows so concurrent debits serialize on this renewal
    // and cannot observe a partial (expire-only) state.
    const locked = await tx
      .select({
        entryType: creditLedger.entryType,
        amountMicros: creditLedger.amountMicros,
        idempotencyKey: creditLedger.idempotencyKey,
      })
      .from(creditLedger)
      .where(sql`${creditLedger.stripeCustomerId} = ${stripeCustomerId}`)
      .for("update");

    // Idempotent replay: the grant marker is the authoritative "already ran"
    // signal because it is always written on a paid renewal (unlike the expire
    // row, which is absent when there was no leftover balance). If the grant
    // exists this renewal already committed — do nothing so a retry cannot
    // expire the fresh grant.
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

    // Expire the remaining balance (rollover off). Skip when a prior run
    // already expired this cycle or there is nothing left to expire.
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

    // Grant the new allotment in the same transaction.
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

/** Sum of overage debits for a customer (positive micro-USD) for reconciliation. */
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

export function isLedgerEnabled(): boolean {
  const raw = process.env.BILLING_LEDGER_ENABLED;
  if (raw === undefined) {
    return false;
  }
  return ["1", "true", "yes", "on"].includes(raw.trim().toLowerCase());
}
