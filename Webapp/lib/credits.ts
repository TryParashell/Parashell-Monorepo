import { getStripe } from "@/lib/stripe";

const STRIPE_CUSTOMER_ID_PATTERN = /^cus_[A-Za-z0-9]{14,50}$/;

function validateStripeCustomerId(id: string): void {
  if (!id || !STRIPE_CUSTOMER_ID_PATTERN.test(id)) {
    throw new Error(`Invalid Stripe customer ID format: ${id}`);
  }
}

export async function getCreditBalance(
  stripeCustomerId: string
): Promise<number> {
  validateStripeCustomerId(stripeCustomerId);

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
      err instanceof Error ? err.message : err
    );
    return 0;
  }
}

export async function createCreditGrant(
  stripeCustomerId: string,
  amountDollars: number,
  planName: string,
  expiresAt: Date,
  idempotencyKey: string
): Promise<string> {
  validateStripeCustomerId(stripeCustomerId);

  if (amountDollars <= 0) {
    throw new Error(
      `Invalid credit grant amount: ${amountDollars}. Must be positive.`
    );
  }

  if (!idempotencyKey || idempotencyKey.length > 255) {
    throw new Error("Invalid idempotency key");
  }

  const stripe = await getStripe();
  const grant = await stripe.billing.creditGrants.create(
    {
      customer: stripeCustomerId,
      name: `${planName} plan — ${amountDollars} credits`,
      amount: {
        type: "monetary",
        monetary: {
          value: Math.round(amountDollars * 100),
          currency: "usd",
        },
      },
      applicability_config: {
        scope: {
          price_type: "metered",
        },
      },
      category: "paid",
      expires_at: Math.floor(expiresAt.getTime() / 1000),
    },
    {
      idempotencyKey,
    }
  );

  return grant.id;
}

export async function voidActiveGrants(
  stripeCustomerId: string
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
          err instanceof Error ? err.message : err
        );
      }
    }
  }
}
