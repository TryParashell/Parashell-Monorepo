import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";
import Stripe from "stripe";
import { getStripe } from "@/lib/stripe";
import { getSecret } from "@/lib/doppler";
import { getDb } from "@/lib/db";
import { processedWebhookEvents } from "@/lib/schema";
import { eq } from "drizzle-orm";
import {
  getUserByStripeCustomerId,
  updateUserSubscription,
} from "@/lib/user";
import { createCreditGrant, voidActiveGrants } from "@/lib/credits";
import { getPlanByStripePriceId, getPlanBySlug } from "@/lib/plans";

const WEBHOOK_TOLERANCE_SECONDS = 300;

function resolveSubscriptionPlan(subscription: Stripe.Subscription) {
  if (!subscription.items?.data?.length) {
    return null;
  }
  for (const item of subscription.items.data) {
    const plan = getPlanByStripePriceId(item.price.id);
    if (plan) {
      return plan;
    }
  }
  return null;
}

function getSubscriptionPeriodEnd(
  subscription: Stripe.Subscription
): Date | null {
  const firstItem = subscription.items?.data?.[0];
  if (firstItem?.current_period_end) {
    return new Date(firstItem.current_period_end * 1000);
  }
  return null;
}

function getInvoiceCustomerId(invoice: Stripe.Invoice): string | null {
  if (typeof invoice.customer === "string") {
    return invoice.customer;
  }
  return invoice.customer?.id ?? null;
}

function getInvoiceSubscriptionId(invoice: Stripe.Invoice): string | null {
  if (!invoice.parent?.subscription_details?.subscription) {
    return null;
  }
  const sub = invoice.parent.subscription_details.subscription;
  if (typeof sub === "string") {
    return sub;
  }
  return sub.id ?? null;
}

async function isEventAlreadyProcessed(eventId: string): Promise<boolean> {
  const db = await getDb();
  const existing = await db
    .select()
    .from(processedWebhookEvents)
    .where(eq(processedWebhookEvents.eventId, eventId))
    .limit(1);
  return existing.length > 0;
}

async function markEventProcessed(
  eventId: string,
  eventType: string
): Promise<void> {
  const db = await getDb();
  await db
    .insert(processedWebhookEvents)
    .values({
      eventId,
      eventType,
      processedAt: new Date(),
    })
    .onConflictDoNothing();
}

async function handleSubscriptionCreated(
  subscription: Stripe.Subscription,
  eventId: string
) {
  const customerId =
    typeof subscription.customer === "string"
      ? subscription.customer
      : subscription.customer.id;

  const plan = resolveSubscriptionPlan(subscription);
  if (!plan) {
    console.warn(
      `[webhook] subscription.created: no matching plan for subscription ${subscription.id}, customer ${customerId}`
    );
    return;
  }

  const user = await getUserByStripeCustomerId(customerId);
  if (!user) {
    console.warn(
      `[webhook] subscription.created: no user found for customer ${customerId}`
    );
    return;
  }

  const periodEnd = getSubscriptionPeriodEnd(subscription);

  await updateUserSubscription({
    stripeCustomerId: customerId,
    subscriptionId: subscription.id,
    subscriptionStatus: subscription.status,
    planName: plan.slug,
    currentPeriodEnd: periodEnd,
  });

  const expiresAt =
    periodEnd ?? new Date(Date.now() + 30 * 24 * 60 * 60 * 1000);

  await createCreditGrant(
    customerId,
    plan.includedCredits,
    plan.name,
    expiresAt,
    `grant_${eventId}`
  );
}

async function handleInvoicePaid(
  invoice: Stripe.Invoice,
  eventId: string
) {
  const subscriptionId = getInvoiceSubscriptionId(invoice);
  if (!subscriptionId) {
    return;
  }

  const billingReason = invoice.billing_reason;
  if (billingReason !== "subscription_cycle") {
    return;
  }

  const customerId = getInvoiceCustomerId(invoice);
  if (!customerId) {
    return;
  }

  const user = await getUserByStripeCustomerId(customerId);
  if (!user) {
    console.warn(
      `[webhook] invoice.paid: no user found for customer ${customerId}`
    );
    return;
  }

  const stripe = await getStripe();
  const subscription = await stripe.subscriptions.retrieve(subscriptionId);
  const plan = resolveSubscriptionPlan(subscription);
  if (!plan) {
    console.warn(
      `[webhook] invoice.paid: no matching plan for subscription ${subscriptionId}`
    );
    return;
  }

  const periodEnd = getSubscriptionPeriodEnd(subscription);

  await updateUserSubscription({
    stripeCustomerId: customerId,
    subscriptionId: subscription.id,
    subscriptionStatus: subscription.status,
    planName: plan.slug,
    currentPeriodEnd: periodEnd,
  });

  const expiresAt =
    periodEnd ?? new Date(Date.now() + 30 * 24 * 60 * 60 * 1000);

  await createCreditGrant(
    customerId,
    plan.includedCredits,
    plan.name,
    expiresAt,
    `grant_${eventId}`
  );
}

async function handleInvoicePaymentFailed(invoice: Stripe.Invoice) {
  const customerId = getInvoiceCustomerId(invoice);
  if (!customerId) {
    return;
  }

  if (invoice.status !== "open") {
    return;
  }

  const subscriptionId = getInvoiceSubscriptionId(invoice);
  const user = await getUserByStripeCustomerId(customerId);

  await updateUserSubscription({
    stripeCustomerId: customerId,
    subscriptionId: subscriptionId,
    subscriptionStatus: "past_due",
    planName: user?.planName ?? "free",
    currentPeriodEnd: null,
  });
}

async function handleSubscriptionDeleted(subscription: Stripe.Subscription) {
  const customerId =
    typeof subscription.customer === "string"
      ? subscription.customer
      : subscription.customer.id;

  await updateUserSubscription({
    stripeCustomerId: customerId,
    subscriptionId: null,
    subscriptionStatus: null,
    planName: "free",
    currentPeriodEnd: null,
  });
}

async function handleSubscriptionUpdated(
  subscription: Stripe.Subscription,
  eventId: string
) {
  const customerId =
    typeof subscription.customer === "string"
      ? subscription.customer
      : subscription.customer.id;

  const plan = resolveSubscriptionPlan(subscription);
  if (!plan) {
    console.warn(
      `[webhook] subscription.updated: no matching plan for subscription ${subscription.id}`
    );
    return;
  }

  const user = await getUserByStripeCustomerId(customerId);
  if (!user) {
    console.warn(
      `[webhook] subscription.updated: no user found for customer ${customerId}`
    );
    return;
  }

  const previousPlan = getPlanBySlug(user.planName);
  const isUpgrade =
    previousPlan && plan.includedCredits > previousPlan.includedCredits;

  const periodEnd = getSubscriptionPeriodEnd(subscription);

  await updateUserSubscription({
    stripeCustomerId: customerId,
    subscriptionId: subscription.id,
    subscriptionStatus: subscription.status,
    planName: plan.slug,
    currentPeriodEnd: periodEnd,
  });

  if (isUpgrade) {
    await voidActiveGrants(customerId);

    const expiresAt =
      periodEnd ?? new Date(Date.now() + 30 * 24 * 60 * 60 * 1000);

    await createCreditGrant(
      customerId,
      plan.includedCredits,
      plan.name,
      expiresAt,
      `upgrade_${eventId}`
    );
  }
}

export async function POST(request: NextRequest) {
  const webhookSecret = await getSecret("STRIPE_WEBHOOK_SECRET");
  if (!webhookSecret) {
    console.error("[webhook] STRIPE_WEBHOOK_SECRET is not configured");
    return NextResponse.json(
      { error: "Webhook secret not configured" },
      { status: 500 }
    );
  }

  const stripeClient = await getStripe();

  const body = await request.text();
  const signature = request.headers.get("stripe-signature");

  if (!signature) {
    return NextResponse.json(
      { error: "Missing stripe-signature header" },
      { status: 400 }
    );
  }

  let event: Stripe.Event;

  try {
    event = stripeClient.webhooks.constructEvent(
      body,
      signature,
      webhookSecret
    );
  } catch (err) {
    console.error(
      `[webhook] Signature verification failed: ${err instanceof Error ? err.message : "Unknown verification error"}`
    );
    return NextResponse.json(
      { error: "Webhook signature verification failed" },
      { status: 400 }
    );
  }

  const eventAgeSeconds = Math.abs(
    Date.now() / 1000 - (event.created ?? 0)
  );
  if (eventAgeSeconds > WEBHOOK_TOLERANCE_SECONDS) {
    console.warn(
      `[webhook] Rejecting stale event ${event.id} (age: ${Math.round(eventAgeSeconds)}s)`
    );
    return NextResponse.json(
      { error: "Event too old" },
      { status: 400 }
    );
  }

  const alreadyProcessed = await isEventAlreadyProcessed(event.id);
  if (alreadyProcessed) {
    return NextResponse.json({ received: true, deduplicated: true });
  }

  try {
    switch (event.type) {
      case "customer.subscription.created":
        await handleSubscriptionCreated(
          event.data.object as Stripe.Subscription,
          event.id
        );
        break;
      case "invoice.paid":
        await handleInvoicePaid(
          event.data.object as Stripe.Invoice,
          event.id
        );
        break;
      case "invoice.payment_failed":
        await handleInvoicePaymentFailed(
          event.data.object as Stripe.Invoice
        );
        break;
      case "customer.subscription.deleted":
        await handleSubscriptionDeleted(
          event.data.object as Stripe.Subscription
        );
        break;
      case "customer.subscription.updated":
        await handleSubscriptionUpdated(
          event.data.object as Stripe.Subscription,
          event.id
        );
        break;
    }

    await markEventProcessed(event.id, event.type);
  } catch (err) {
    const message =
      err instanceof Error ? err.message : "Unknown processing error";
    console.error(
      `[webhook] Error processing event ${event.id} (${event.type}): ${message}`
    );
    return NextResponse.json(
      { error: "Webhook processing failed" },
      { status: 500 }
    );
  }

  return NextResponse.json({ received: true });
}
