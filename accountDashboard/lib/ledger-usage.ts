import { debitUsage, usdToMicros, type DebitResult } from "@/lib/ledger";

export async function debitLedgerUsage(params: {
  stripeCustomerId: string;
  rawUsd: number;
  creditMarkup: number;
  idempotencyKey: string;
  cycleId?: string | null;
}): Promise<DebitResult> {
  const rawMicros = usdToMicros(params.rawUsd);
  if (rawMicros <= 0n) {
    return {
      creditDebitMicros: 0n,
      balanceAfterMicros: 0n,
      applied: false,
    };
  }

  return debitUsage({
    stripeCustomerId: params.stripeCustomerId,
    rawMicros,
    creditMarkup: params.creditMarkup,
    idempotencyKey: params.idempotencyKey,
    cycleId: params.cycleId ?? null,
    metadata: { rawUsd: params.rawUsd },
  });
}
