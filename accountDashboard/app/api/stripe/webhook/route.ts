import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";
import type Stripe from "stripe";
import { getStripe } from "@/lib/stripe";
import { getPlanByStripePriceId, type Plan } from "@/lib/plans";
import { grantPlanCredits } from "@/lib/credits";
import { grantPromoCredits, voidPromoGrant } from "@/lib/promo-credits";
import { grantPaidCredits, voidPaidGrant } from "@/lib/paid-credits";
import { expireBalance, renewCycle, usdToMicros } from "@/lib/ledger";
import { linkStripeCustomer } from "@/lib/user";
import {
  resolveCheckoutIdentity,
  computeIdentityHashes,
  recordIdentityHashes,
  gateFreePlanGrant,
} from "@/lib/anti-fraud";
import {
  claimWebhookEvent,
  markWebhookEventProcessed,
} from "@/lib/stripe-webhook-events";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

const GRANT_BILLING_REASONS = new Set<Stripe.Invoice["billing_reason"]>([
  "subscription_create",
  "subscription_cycle",
]);

function extractId(
  value: string | { id: string } | null | undefined,
): string | null {
  if (!value) {
    return null;
  }
  return typeof value === "string" ? value : value.id;
}

function extractSubscriptionIdFromInvoice(
  invoice: Stripe.Invoice,
): string | null {
  const parent = (
    invoice as unknown as {
      parent?: {
        subscription_details?: { subscription?: string | { id: string } };
      };
    }
  ).parent;
  const fromParent = extractId(parent?.subscription_details?.subscription);
  if (fromParent) {
    return fromParent;
  }

  const legacy = (
    invoice as unknown as { subscription?: string | { id: string } | null }
  ).subscription;
  return extractId(legacy);
}

function resolvePlanFromSubscription(
  subscription: Stripe.Subscription,
): Plan | null {
  for (const item of subscription.items.data) {
    const plan = getPlanByStripePriceId(item.price.id);
    if (plan) {
      return plan;
    }
  }
  return null;
}

function resolvePeriodEnd(subscription: Stripe.Subscription): Date | null {
  const periodEnd = subscription.items.data[0]?.current_period_end;
  return typeof periodEnd === "number" && periodEnd > 0
    ? new Date(periodEnd * 1000)
    : null;
}

async function resolveWorkosIdFromCustomer(
  stripe: Stripe,
  customerId: string,
): Promise<string | null> {
  try {
    const customer = await stripe.customers.retrieve(customerId);
    if (customer.deleted) {
      return null;
    }
    const workosId = customer.metadata?.workos_id;
    return typeof workosId === "string" && workosId.length > 0
      ? workosId
      : null;
  } catch (err) {
    console.error(
      `[stripe-webhook] Failed to retrieve customer ${customerId}:`,
      err instanceof Error ? err.message : err,
    );
    return null;
  }
}

async function handleInvoicePaid(
  stripe: Stripe,
  invoice: Stripe.Invoice,
): Promise<void> {
  if (
    !invoice.billing_reason ||
    !GRANT_BILLING_REASONS.has(invoice.billing_reason)
  ) {
    return;
  }

  const customerId = extractId(invoice.customer);
  if (!customerId) {
    return;
  }

  const subscriptionId = extractSubscriptionIdFromInvoice(invoice);
  if (!subscriptionId) {
    return;
  }

  const subscription = await stripe.subscriptions.retrieve(subscriptionId);
  const plan = resolvePlanFromSubscription(subscription);
  if (!plan) {
    return;
  }

  const periodEnd = resolvePeriodEnd(subscription);
  const cycleId = `${subscription.id}:${
    periodEnd ? periodEnd.toISOString() : "none"
  }`;

  if (invoice.billing_reason === "subscription_cycle") {
    const grantMicros = usdToMicros(plan.includedCredits);
    await renewCycle({
      stripeCustomerId: customerId,
      grantMicros,
      expireIdempotencyKey: `expire_${invoice.id}`,
      grantIdempotencyKey: `grant_plan_credits_${invoice.id}`,
      cycleId,
      expireMetadata: {
        source: "cycle_renewal",
        invoice_id: invoice.id ?? null,
      },
      grantMetadata: { plan_slug: plan.slug, source: "plan_grant" },
    });
    return;
  }

  const invoiceId = invoice.id;
  if (!invoiceId) {
    return;
  }

  const identity = await resolveCheckoutIdentity({
    stripe,
    customerId,
    subscription,
    invoice,
  });

  if (plan.slug === "free") {
    const decision = await gateFreePlanGrant({
      stripeCustomerId: customerId,
      invoiceId,
      subscriptionId: subscription.id,
      cycleId,
      grantMicros: usdToMicros(plan.includedCredits),
      planSlug: plan.slug,
      identity,
    });
    if (decision.blocked) {
      console.log(
        `[stripe-webhook] Free-plan promo credits withheld for ${customerId} (invoice ${invoiceId})`,
      );
    }
    return;
  }

  await recordIdentityHashes(computeIdentityHashes(identity));

  await grantPlanCredits({
    stripeCustomerId: customerId,
    plan,
    idempotencyKey: `plan_credits_${invoiceId}`,
    cycleId,
  });
}

async function handleSubscriptionChange(
  stripe: Stripe,
  subscription: Stripe.Subscription,
): Promise<void> {
  const customerId = extractId(subscription.customer);
  if (!customerId) {
    return;
  }

  const metadataWorkosId = subscription.metadata?.workos_id;
  const workosId =
    typeof metadataWorkosId === "string" && metadataWorkosId.length > 0
      ? metadataWorkosId
      : await resolveWorkosIdFromCustomer(stripe, customerId);

  if (workosId) {
    await linkStripeCustomer(workosId, customerId);
  }
}

async function handleSubscriptionDeleted(
  subscription: Stripe.Subscription,
): Promise<void> {
  const customerId = extractId(subscription.customer);
  if (!customerId) {
    return;
  }
  await expireBalance({
    stripeCustomerId: customerId,
    idempotencyKey: `expire_sub_deleted_${subscription.id}`,
    cycleId: subscription.id,
    metadata: { source: "subscription_deleted" },
  });
}

async function handleCheckoutCompleted(
  stripe: Stripe,
  session: Stripe.Checkout.Session,
): Promise<void> {
  const customerId = extractId(session.customer);
  if (!customerId) {
    return;
  }

  const workosId = await resolveWorkosIdFromCustomer(stripe, customerId);
  if (workosId) {
    await linkStripeCustomer(workosId, customerId);
  }
}

const CENTS_TO_MICROS = 10_000n;

function promoGrantMicros(grant: Stripe.Billing.CreditGrant): bigint | null {
  const amount = grant.amount as {
    type?: string;
    monetary?: { value?: number; currency?: string } | null;
  } | null;
  if (!amount || amount.type !== "monetary" || !amount.monetary) {
    return null;
  }
  const { value, currency } = amount.monetary;
  if (typeof value !== "number" || !Number.isFinite(value) || value <= 0) {
    return null;
  }
  if (currency !== "usd") {
    return null;
  }
  return BigInt(Math.round(value)) * CENTS_TO_MICROS;
}

function promoGrantExpiry(grant: Stripe.Billing.CreditGrant): Date | null {
  return typeof grant.expires_at === "number" && grant.expires_at > 0
    ? new Date(grant.expires_at * 1000)
    : null;
}

async function handleCreditGrantCreated(
  stripe: Stripe,
  grant: Stripe.Billing.CreditGrant,
): Promise<void> {
  if (grant.voided_at) {
    return;
  }
  if (grant.category !== "promotional" && grant.category !== "paid") {
    return;
  }

  const customerId = extractId(grant.customer);
  if (!customerId) {
    return;
  }

  const amountMicros = promoGrantMicros(grant);
  if (amountMicros === null) {
    return;
  }

  const workosId = await resolveWorkosIdFromCustomer(stripe, customerId);
  if (workosId) {
    await linkStripeCustomer(workosId, customerId);
  }

  const grantParams = {
    stripeCustomerId: customerId,
    creditGrantId: grant.id,
    amountMicros,
    expiresAt: promoGrantExpiry(grant),
    metadata: { name: grant.name ?? null },
  };

  if (grant.category === "paid") {
    await grantPaidCredits(grantParams);
    return;
  }

  await grantPromoCredits(grantParams);
}

function grantHasExpired(grant: Stripe.Billing.CreditGrant): boolean {
  return (
    typeof grant.expires_at === "number" &&
    grant.expires_at > 0 &&
    grant.expires_at * 1000 <= Date.now()
  );
}

async function handleCreditGrantUpdated(
  grant: Stripe.Billing.CreditGrant,
): Promise<void> {
  if (grant.category !== "promotional" && grant.category !== "paid") {
    return;
  }

  const voided = Boolean(grant.voided_at);
  const expired = grantHasExpired(grant);
  if (!voided && !expired) {
    return;
  }

  const customerId = extractId(grant.customer);
  if (!customerId) {
    return;
  }

  const voidParams = {
    stripeCustomerId: customerId,
    creditGrantId: grant.id,
    metadata: {
      name: grant.name ?? null,
      reason: voided ? "voided" : "expired",
    },
  };

  if (grant.category === "paid") {
    await voidPaidGrant(voidParams);
    return;
  }

  await voidPromoGrant(voidParams);
}

async function processEvent(
  stripe: Stripe,
  event: Stripe.Event,
): Promise<void> {
  switch (event.type) {
    case "checkout.session.completed":
      await handleCheckoutCompleted(
        stripe,
        event.data.object as Stripe.Checkout.Session,
      );
      break;
    case "customer.subscription.created":
    case "customer.subscription.updated":
      await handleSubscriptionChange(
        stripe,
        event.data.object as Stripe.Subscription,
      );
      break;
    case "customer.subscription.deleted":
      await handleSubscriptionDeleted(event.data.object as Stripe.Subscription);
      break;
    case "invoice.paid":
      await handleInvoicePaid(stripe, event.data.object as Stripe.Invoice);
      break;
    case "billing.credit_grant.created":
      await handleCreditGrantCreated(
        stripe,
        event.data.object as Stripe.Billing.CreditGrant,
      );
      break;
    case "billing.credit_grant.updated":
      await handleCreditGrantUpdated(
        event.data.object as Stripe.Billing.CreditGrant,
      );
      break;
    default:
      break;
  }
}

export async function POST(request: NextRequest) {
  const webhookSecret = process.env.STRIPE_WEBHOOK_SECRET;
  if (!webhookSecret) {
    console.error("[stripe-webhook] STRIPE_WEBHOOK_SECRET is not configured");
    return NextResponse.json(
      { error: "Webhook is not configured" },
      { status: 500 },
    );
  }

  const signature = request.headers.get("stripe-signature");
  if (!signature) {
    return NextResponse.json(
      { error: "Missing stripe-signature header" },
      { status: 400 },
    );
  }

  const [payload, stripe] = await Promise.all([request.text(), getStripe()]);

  let event: Stripe.Event;
  try {
    event = await stripe.webhooks.constructEventAsync(
      payload,
      signature,
      webhookSecret,
    );
  } catch (err) {
    console.error(
      "[stripe-webhook] Signature verification failed:",
      err instanceof Error ? err.message : err,
    );
    return NextResponse.json({ error: "Invalid signature" }, { status: 400 });
  }

  let claim: Awaited<ReturnType<typeof claimWebhookEvent>>;
  try {
    claim = await claimWebhookEvent(event.id, event.type);
  } catch (err) {
    console.error(
      `[stripe-webhook] Failed to claim event ${event.id}:`,
      err instanceof Error ? err.message : err,
    );
    return NextResponse.json(
      { error: "Failed to record event" },
      { status: 500 },
    );
  }

  if (claim === "duplicate") {
    return NextResponse.json({ received: true, duplicate: true });
  }

  try {
    await processEvent(stripe, event);
    await markWebhookEventProcessed(event.id);
  } catch (err) {
    console.error(
      `[stripe-webhook] Failed to process event ${event.id} (${event.type}):`,
      err instanceof Error ? err.message : err,
    );
    return NextResponse.json(
      { error: "Failed to process event" },
      { status: 500 },
    );
  }

  return NextResponse.json({ received: true });
}
