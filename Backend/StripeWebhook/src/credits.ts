import { getStripe } from "./stripe.js";

const STRIPE_CUSTOMER_ID_PATTERN = /^cus_[A-Za-z0-9]{14,50}$/;
const MAX_IDEMPOTENCY_KEY_LENGTH = 255;

function assertCustomerId(id: string): void {
  if (!STRIPE_CUSTOMER_ID_PATTERN.test(id)) {
    throw new Error(`Invalid Stripe customer ID format: ${id}`);
  }
}

export async function createMonetaryCreditGrant(params: {
  stripeCustomerId: string;
  amountDollars: number;
  planName: string;
  expiresAt: Date;
  idempotencyKey: string;
}): Promise<string> {
  assertCustomerId(params.stripeCustomerId);

  if (!Number.isFinite(params.amountDollars) || params.amountDollars <= 0) {
    throw new Error(
      `Invalid credit grant amount: ${params.amountDollars}. Must be a positive number.`
    );
  }

  if (
    params.idempotencyKey.length === 0 ||
    params.idempotencyKey.length > MAX_IDEMPOTENCY_KEY_LENGTH
  ) {
    throw new Error("Invalid idempotency key length");
  }

  const expiresAtSeconds = Math.floor(params.expiresAt.getTime() / 1000);
  if (!Number.isFinite(expiresAtSeconds) || expiresAtSeconds <= 0) {
    throw new Error("Invalid credit grant expiry");
  }

  const stripe = getStripe();
  const grant = await stripe.billing.creditGrants.create(
    {
      customer: params.stripeCustomerId,
      name: `${params.planName} plan — ${params.amountDollars} credits`,
      amount: {
        type: "monetary",
        monetary: {
          value: Math.round(params.amountDollars * 100),
          currency: "usd",
        },
      },
      applicability_config: {
        scope: {
          price_type: "metered",
        },
      },
      category: "paid",
      expires_at: expiresAtSeconds,
    },
    {
      idempotencyKey: params.idempotencyKey,
    }
  );

  return grant.id;
}

export async function voidActiveGrants(
  stripeCustomerId: string
): Promise<void> {
  assertCustomerId(stripeCustomerId);

  const stripe = getStripe();

  for await (const grant of stripe.billing.creditGrants.list({
    customer: stripeCustomerId,
    limit: 100,
  })) {
    if (grant.voided_at === null) {
      await stripe.billing.creditGrants.voidGrant(grant.id);
    }
  }
}
