import {
  debitUsage,
  usdToMicros,
  type DebitResult,
} from "@/lib/ledger";

/**
 * Convert a raw model cost (USD) into a ledger debit. The credit/overage
 * markup split is computed inside `debitUsage` under the `FOR UPDATE` lock
 * using the locked balance, so concurrent debits that drain the balance
 * between requests still bill the overage portion at the correct rate.
 *
 * Idempotent per idempotencyKey: a duplicate/late report returns the original
 * split without debiting again, so retries from the proxy are safe.
 */
export async function debitLedgerUsage(params: {
  stripeCustomerId: string;
  rawUsd: number;
  creditMarkup: number;
  overageMarkup: number;
  overagesEnabled: boolean;
  idempotencyKey: string;
  cycleId?: string | null;
}): Promise<DebitResult> {
  const rawMicros = usdToMicros(params.rawUsd);
  if (rawMicros <= 0n) {
    return {
      creditDebitMicros: 0n,
      overageMicros: 0n,
      balanceAfterMicros: 0n,
      applied: false,
    };
  }

  return debitUsage({
    stripeCustomerId: params.stripeCustomerId,
    rawMicros,
    creditMarkup: params.creditMarkup,
    overageMarkup: params.overageMarkup,
    idempotencyKey: params.idempotencyKey,
    overagesEnabled: params.overagesEnabled,
    cycleId: params.cycleId ?? null,
    metadata: { rawUsd: params.rawUsd },
  });
}
