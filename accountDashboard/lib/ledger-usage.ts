import { debitUsage, usdToMicros, type DebitResult } from "@/lib/ledger";

export async function debitLedgerUsage(params: {
  stripeCustomerId: string;
  rawUsd: number;
  creditMarkup: number;
  overageMarkup: number;
  overagesEnabled: boolean;
  overageLimitMicros?: bigint | null;
  idempotencyKey: string;
  cycleId?: string | null;
}): Promise<DebitResult> {
  const rawMicros = usdToMicros(params.rawUsd);
  if (rawMicros <= 0n) {
    return {
      creditDebitMicros: 0n,
      overageMicros: 0n,
      overageBlockedMicros: 0n,
      balanceAfterMicros: 0n,
      applied: false,
      overageAlreadyMetered: false,
    };
  }

  return debitUsage({
    stripeCustomerId: params.stripeCustomerId,
    rawMicros,
    creditMarkup: params.creditMarkup,
    overageMarkup: params.overageMarkup,
    idempotencyKey: params.idempotencyKey,
    overagesEnabled: params.overagesEnabled,
    overageLimitMicros: params.overageLimitMicros ?? null,
    cycleId: params.cycleId ?? null,
    metadata: { rawUsd: params.rawUsd },
  });
}
