import type { Plan } from "@/lib/plans";
import { getLedgerBalanceUsd, grantCredits, usdToMicros } from "@/lib/ledger";

const STRIPE_CUSTOMER_ID_PATTERN = /^cus_[A-Za-z0-9]{14,50}$/;

function validateStripeCustomerId(id: string): void {
  if (!id || !STRIPE_CUSTOMER_ID_PATTERN.test(id)) {
    throw new Error(`Invalid Stripe customer ID format: ${id}`);
  }
}

// The ledger is the always-on source of truth, but it is only correct once the
// one-time backfill has seeded each customer's balance from their prior Stripe
// credit grants. Deploying against an un-backfilled ledger would silently read
// every balance as 0 and hard-block or misprice paying customers. This guard
// makes that a loud, fail-closed error instead of silent data loss: production
// must set BILLING_LEDGER_BACKFILLED=true (after `pnpm billing:backfill
// --commit`) before the ledger read paths are trusted. It is a one-time deploy
// assertion, not a runtime legacy/ledger toggle.
function assertLedgerBackfilled(): void {
  if (process.env.NODE_ENV !== "production") {
    return;
  }
  if (process.env.BILLING_LEDGER_BACKFILLED !== "true") {
    throw new Error(
      "credit_ledger has not been marked backfilled: set " +
        "BILLING_LEDGER_BACKFILLED=true after running `pnpm billing:backfill " +
        "--commit` against this database. Refusing to read a possibly-empty " +
        "ledger balance for a paying customer.",
    );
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
  assertLedgerBackfilled();
  return getLedgerBalanceUsd(stripeCustomerId);
}
