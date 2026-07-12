import { getStripe } from "@/lib/stripe";
import type { Plan } from "@/lib/plans";
import {
  getLedgerBalanceUsd,
  grantCredits,
  usdToMicros,
  isLedgerEnabled,
} from "@/lib/ledger";

const STRIPE_CUSTOMER_ID_PATTERN = /^cus_[A-Za-z0-9]{14,50}$/;

function validateStripeCustomerId(id: string): void {
  if (!id || !STRIPE_CUSTOMER_ID_PATTERN.test(id)) {
    throw new Error(`Invalid Stripe customer ID format: ${id}`);
  }
}

export async function grantPlanCredits(params: {
  stripeCustomerId: string;
  plan: Plan;
  idempotencyKey: string;
  expiresAt: Date | null;
  cycleId?: string | null;
}): Promise<void> {
  const { stripeCustomerId, plan, idempotencyKey, expiresAt } = params;
  validateStripeCustomerId(stripeCustomerId);

  const value = Math.round(plan.includedCredits * 100);
  if (value <= 0) {
    return;
  }

  if (!idempotencyKey) {
    throw new Error("idempotencyKey is required to grant plan credits");
  }

  // Ledger is the source of truth for the live balance. Record the monthly
  // allotment as a positive entry; idempotent per idempotencyKey so a webhook
  // retry never double-grants.
  if (isLedgerEnabled()) {
    await grantCredits({
      stripeCustomerId,
      amountMicros: usdToMicros(plan.includedCredits),
      idempotencyKey: `grant_${idempotencyKey}`,
      cycleId: params.cycleId ?? null,
      metadata: { plan_slug: plan.slug, source: "plan_grant" },
    });
    return;
  }

  const stripe = await getStripe();

  const expiresAtSeconds =
    expiresAt && expiresAt.getTime() > Date.now()
      ? Math.floor(expiresAt.getTime() / 1000)
      : undefined;

  await stripe.billing.creditGrants.create(
    {
      customer: stripeCustomerId,
      name: `${plan.name} plan credits`,
      category: "promotional",
      amount: {
        type: "monetary",
        monetary: { currency: "usd", value },
      },
      applicability_config: {
        scope: { price_type: "metered" },
      },
      ...(expiresAtSeconds ? { expires_at: expiresAtSeconds } : {}),
      metadata: {
        plan_slug: plan.slug,
      },
    },
    { idempotencyKey },
  );
}

export async function getCreditBalance(
  stripeCustomerId: string,
): Promise<number> {
  validateStripeCustomerId(stripeCustomerId);

  // Ledger is authoritative when enabled: the balance is the signed sum of
  // every entry, giving true real-time gating instead of Stripe's eventually
  // consistent credit-grant summary.
  if (isLedgerEnabled()) {
    return getLedgerBalanceUsd(stripeCustomerId);
  }

  const stripe = await getStripe();

  try {
    const summary = await stripe.billing.creditBalanceSummary.retrieve({
      customer: stripeCustomerId,
      filter: {
        type: "applicability_scope",
        applicability_scope: { price_type: "metered" },
      },
    });

    const balance = summary.balances?.[0];
    if (!balance) {
      return 0;
    }

    return (balance.available_balance.monetary?.value ?? 0) / 100;
  } catch (err) {
    console.error(
      `[credits] Failed to retrieve credit balance for ${stripeCustomerId}:`,
      err instanceof Error ? err.message : err,
    );
    return 0;
  }
}

export async function voidActiveGrants(
  stripeCustomerId: string,
): Promise<void> {
  validateStripeCustomerId(stripeCustomerId);

  const stripe = await getStripe();
  const grants = await stripe.billing.creditGrants.list({
    customer: stripeCustomerId,
  });

  for (const grant of grants.data) {
    if (grant.voided_at === null) {
      try {
        await stripe.billing.creditGrants.voidGrant(grant.id);
      } catch (err) {
        console.error(
          `[credits] Failed to void grant ${grant.id} for ${stripeCustomerId}:`,
          err instanceof Error ? err.message : err,
        );
      }
    }
  }
}
