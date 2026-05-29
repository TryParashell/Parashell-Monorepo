import Stripe from "stripe";
import type { WebhookConfig } from "./config.js";
import { findUserByStripeCustomerId } from "./db.js";
import { createMonetaryCreditGrant, voidActiveGrants } from "./credits.js";
import {
  getCustomerId,
  getPlanByPriceId,
  getSubscriptionPeriodEnd,
  resolveGrantExpiry,
  resolveSubscriptionPlan,
} from "./plans.js";
import { getStripe } from "./stripe.js";
import { logger } from "./logger.js";

export const HANDLED_EVENT_TYPES: ReadonlySet<Stripe.Event["type"]> = new Set([
  "customer.subscription.created",
  "customer.subscription.updated",
  "invoice.paid",
]);

function getInvoiceSubscriptionId(invoice: Stripe.Invoice): string | null {
  const subscription = invoice.parent?.subscription_details?.subscription;
  if (typeof subscription === "string") {
    return subscription;
  }
  return subscription?.id ?? null;
}

async function grantPlanCredits(params: {
  stripeCustomerId: string;
  planName: string;
  amountDollars: number;
  periodEnd: Date | null;
  idempotencyKey: string;
}): Promise<void> {
  const grantId = await createMonetaryCreditGrant({
    stripeCustomerId: params.stripeCustomerId,
    amountDollars: params.amountDollars,
    planName: params.planName,
    expiresAt: resolveGrantExpiry(params.periodEnd),
    idempotencyKey: params.idempotencyKey,
  });
  logger.info("credit_grant_created", {
    customerId: params.stripeCustomerId,
    plan: params.planName,
    amountDollars: params.amountDollars,
    grantId,
  });
}

async function handleSubscriptionCreated(
  config: WebhookConfig,
  subscription: Stripe.Subscription,
  eventId: string
): Promise<void> {
  const customerId = getCustomerId(subscription.customer);
  if (customerId === null) {
    logger.warn("subscription_created_missing_customer", {
      subscriptionId: subscription.id,
    });
    return;
  }

  const plan = resolveSubscriptionPlan(config, subscription);
  if (plan === null) {
    logger.warn("subscription_created_no_plan", {
      subscriptionId: subscription.id,
      customerId,
    });
    return;
  }

  const user = await findUserByStripeCustomerId(customerId);
  if (user === null) {
    logger.warn("subscription_created_no_user", { customerId });
    return;
  }

  await grantPlanCredits({
    stripeCustomerId: customerId,
    planName: plan.name,
    amountDollars: plan.includedCredits,
    periodEnd: getSubscriptionPeriodEnd(subscription),
    idempotencyKey: `grant_${eventId}`,
  });
}

async function handleInvoicePaid(
  config: WebhookConfig,
  invoice: Stripe.Invoice,
  eventId: string
): Promise<void> {
  if (invoice.billing_reason !== "subscription_cycle") {
    return;
  }

  const customerId = getCustomerId(invoice.customer);
  if (customerId === null) {
    return;
  }

  const subscriptionId = getInvoiceSubscriptionId(invoice);
  if (subscriptionId === null) {
    return;
  }

  const user = await findUserByStripeCustomerId(customerId);
  if (user === null) {
    logger.warn("invoice_paid_no_user", { customerId });
    return;
  }

  const stripe = getStripe();
  const subscription = await stripe.subscriptions.retrieve(subscriptionId);
  const plan = resolveSubscriptionPlan(config, subscription);
  if (plan === null) {
    logger.warn("invoice_paid_no_plan", { subscriptionId, customerId });
    return;
  }

  await grantPlanCredits({
    stripeCustomerId: customerId,
    planName: plan.name,
    amountDollars: plan.includedCredits,
    periodEnd: getSubscriptionPeriodEnd(subscription),
    idempotencyKey: `grant_${eventId}`,
  });
}

async function handleSubscriptionUpdated(
  config: WebhookConfig,
  subscription: Stripe.Subscription,
  previous: Partial<Stripe.Subscription> | undefined,
  eventId: string
): Promise<void> {
  const customerId = getCustomerId(subscription.customer);
  if (customerId === null) {
    return;
  }

  const currentPlan = resolveSubscriptionPlan(config, subscription);
  if (currentPlan === null) {
    logger.warn("subscription_updated_no_plan", {
      subscriptionId: subscription.id,
      customerId,
    });
    return;
  }

  const previousPriceId = extractPreviousPlanPriceId(previous);
  if (previousPriceId === null) {
    return;
  }

  const previousPlan = getPlanByPriceId(config, previousPriceId);
  if (previousPlan === null) {
    return;
  }

  const isUpgrade = currentPlan.includedCredits > previousPlan.includedCredits;
  if (!isUpgrade) {
    return;
  }

  const user = await findUserByStripeCustomerId(customerId);
  if (user === null) {
    logger.warn("subscription_updated_no_user", { customerId });
    return;
  }

  await voidActiveGrants(customerId);
  await grantPlanCredits({
    stripeCustomerId: customerId,
    planName: currentPlan.name,
    amountDollars: currentPlan.includedCredits,
    periodEnd: getSubscriptionPeriodEnd(subscription),
    idempotencyKey: `upgrade_${eventId}`,
  });
}

function extractPreviousPlanPriceId(
  previous: Partial<Stripe.Subscription> | undefined
): string | null {
  const items = previous?.items?.data;
  if (!Array.isArray(items)) {
    return null;
  }
  for (const item of items) {
    const priceId = item?.price?.id;
    if (typeof priceId === "string") {
      return priceId;
    }
  }
  return null;
}

export async function processEvent(
  config: WebhookConfig,
  event: Stripe.Event
): Promise<void> {
  switch (event.type) {
    case "customer.subscription.created":
      await handleSubscriptionCreated(
        config,
        event.data.object as Stripe.Subscription,
        event.id
      );
      return;
    case "customer.subscription.updated":
      await handleSubscriptionUpdated(
        config,
        event.data.object as Stripe.Subscription,
        event.data.previous_attributes as
          | Partial<Stripe.Subscription>
          | undefined,
        event.id
      );
      return;
    case "invoice.paid":
      await handleInvoicePaid(
        config,
        event.data.object as Stripe.Invoice,
        event.id
      );
      return;
    default:
      return;
  }
}
