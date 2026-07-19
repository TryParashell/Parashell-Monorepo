import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";
import type Stripe from "stripe";
import { getStripe } from "@/lib/stripe";
import { getPlanByStripePriceId, type Plan } from "@/lib/plans";
import { grantPlanCredits } from "@/lib/credits";
import {
  expireBalance,
  renewCycle,
  usdToMicros,
  microsToUsd,
} from "@/lib/ledger";
import { linkStripeCustomer, getUserByStripeCustomerId } from "@/lib/user";
import {
  claimWebhookEvent,
  markWebhookEventProcessed,
} from "@/lib/stripe-webhook-events";
import { ensureOverageItem } from "@/lib/overage-item";
import {
  recordOverageSettlement,
  getMeteredOverageIdentifiers,
} from "@/lib/ledger";
import { cancelMeterEvents } from "@/lib/billing-meter";
import { OVERAGE_SETTLEMENT_FLAG } from "@/lib/overage-settlement";
import {
  markSettlementStatus,
  type SettlementStatus,
} from "@/lib/overage-settlements";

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

  await grantPlanCredits({
    stripeCustomerId: customerId,
    plan,
    idempotencyKey: `plan_credits_${invoice.id}`,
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

  const plan = resolvePlanFromSubscription(subscription);
  if (
    plan &&
    plan.slug !== "free" &&
    (subscription.status === "active" || subscription.status === "trialing")
  ) {
    const dbUser = await getUserByStripeCustomerId(customerId);
    const configuredLimitUsd =
      dbUser?.monthlyOverageLimitMicros != null
        ? microsToUsd(dbUser.monthlyOverageLimitMicros)
        : null;
    const overageReady = await ensureOverageItem(
      subscription.id,
      plan.slug,
      configuredLimitUsd,
    );
    if (!overageReady) {
      throw new Error(
        `Overage billing is not configured for ${subscription.id}`,
      );
    }
  }
}

async function handleOverageSettlementPaid(
  invoice: Stripe.Invoice,
): Promise<void> {
  const metadata = invoice.metadata ?? {};
  if (metadata[OVERAGE_SETTLEMENT_FLAG] !== "true") {
    return;
  }

  const customerId = extractId(invoice.customer);
  if (!customerId || !invoice.id) {
    return;
  }

  let settledMicros = 0n;
  try {
    settledMicros = BigInt(metadata.settle_overage_micros ?? "0");
  } catch {
    settledMicros = 0n;
  }

  const cycleId =
    typeof metadata.cycle_id === "string" && metadata.cycle_id.length > 0
      ? metadata.cycle_id
      : null;

  if (settledMicros > 0n) {
    await recordOverageSettlement({
      stripeCustomerId: customerId,
      settledMicros,
      idempotencyKey: `overage_settle_${invoice.id}`,
      cycleId,
      metadata: { source: "manual_settlement", invoice_id: invoice.id },
    });
  }

  const meterIdentifiers = await getMeteredOverageIdentifiers(
    customerId,
    cycleId,
  );
  await cancelMeterEvents(meterIdentifiers);

  await markSettlementStatus(invoice.id, "paid");
}

async function handleOverageSettlementClosed(
  invoice: Stripe.Invoice,
  status: SettlementStatus,
): Promise<void> {
  const metadata = invoice.metadata ?? {};
  if (metadata[OVERAGE_SETTLEMENT_FLAG] !== "true" || !invoice.id) {
    return;
  }
  await markSettlementStatus(invoice.id, status);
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
      await handleOverageSettlementPaid(event.data.object as Stripe.Invoice);
      await handleInvoicePaid(stripe, event.data.object as Stripe.Invoice);
      break;
    case "invoice.voided":
      await handleOverageSettlementClosed(
        event.data.object as Stripe.Invoice,
        "voided",
      );
      break;
    case "invoice.marked_uncollectible":
      await handleOverageSettlementClosed(
        event.data.object as Stripe.Invoice,
        "uncollectible",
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

  const payload = await request.text();
  const stripe = await getStripe();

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
