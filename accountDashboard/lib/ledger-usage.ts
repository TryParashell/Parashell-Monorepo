import { computeBilledMicros } from "@/lib/pricing-markup";
import {
  debitUsage,
  getLedgerBalanceMicros,
  usdToMicros,
  type DebitResult,
} from "@/lib/ledger";

/**
 * Convert a raw model cost (USD) into a ledger debit. Reads the authoritative
 * balance, applies the credit/overage markup split in integer micro-USD, then
 * atomically records the debit (and any overage) against the ledger.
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
  const balanceMicros = await getLedgerBalanceMicros(params.stripeCustomerId);

  const { billedMicros, creditPortionMicros, overagePortionMicros } =
    computeBilledMicros({
      rawMicros: usdToMicros(params.rawUsd),
      balanceMicros,
      creditMarkup: params.creditMarkup,
      overageMarkup: params.overageMarkup,
      overagesEnabled: params.overagesEnabled,
    });

  if (billedMicros <= 0n) {
    return {
      creditDebitMicros: 0n,
      overageMicros: 0n,
      balanceAfterMicros: balanceMicros,
      applied: false,
    };
  }

  return debitUsage({
    stripeCustomerId: params.stripeCustomerId,
    billedMicros,
    idempotencyKey: params.idempotencyKey,
    overagesEnabled: params.overagesEnabled,
    cycleId: params.cycleId ?? null,
    metadata: {
      rawUsd: params.rawUsd,
      creditPortionMicros: creditPortionMicros.toString(),
      overagePortionMicros: overagePortionMicros.toString(),
    },
  });
}
