import type { Plan } from "@/lib/plans";
import { getLedgerBalanceUsd, grantCredits, usdToMicros } from "@/lib/ledger";

const STRIPE_CUSTOMER_ID_PATTERN = /^cus_[A-Za-z0-9]{14,50}$/;

export function validateStripeCustomerId(id: string): void {
  if (!id || !STRIPE_CUSTOMER_ID_PATTERN.test(id)) {
    throw new Error(`Invalid Stripe customer ID format: ${id}`);
  }
}

export async function grantPlanCredits(params: {
  stripeCustomerId: string;
  plan: Plan;
  idempotencyKey: string;
  cycleId?: string | null;
}): Promise<void> {
  const { stripeCustomerId, plan, idempotencyKey } = params;
  validateStripeCustomerId(stripeCustomerId);

  if (plan.includedCredits <= 0) {
    return;
  }
  if (!idempotencyKey) {
    throw new Error("idempotencyKey is required to grant plan credits");
  }

  await grantCredits({
    stripeCustomerId,
    amountMicros: usdToMicros(plan.includedCredits),
    idempotencyKey: `grant_${idempotencyKey}`,
    cycleId: params.cycleId ?? null,
    metadata: { plan_slug: plan.slug, source: "plan_grant" },
  });
}

export async function getCreditBalance(
  stripeCustomerId: string,
): Promise<number> {
  validateStripeCustomerId(stripeCustomerId);
  return getLedgerBalanceUsd(stripeCustomerId);
}
