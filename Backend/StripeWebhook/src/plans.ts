import Stripe from "stripe";
import type { PlanDefinition, WebhookConfig } from "./config.js";

export function getPlanByPriceId(
  config: WebhookConfig,
  priceId: string
): PlanDefinition | null {
  return config.plans.find((plan) => plan.stripePriceId === priceId) ?? null;
}

export function resolveSubscriptionPlan(
  config: WebhookConfig,
  subscription: Stripe.Subscription
): PlanDefinition | null {
  const items = subscription.items?.data ?? [];
  for (const item of items) {
    const priceId = item.price?.id;
    if (typeof priceId !== "string") {
      continue;
    }
    const plan = getPlanByPriceId(config, priceId);
    if (plan !== null) {
      return plan;
    }
  }
  return null;
}

export function getSubscriptionPeriodEnd(
  subscription: Stripe.Subscription
): Date | null {
  const firstItem = subscription.items?.data?.[0];
  const periodEnd = firstItem?.current_period_end;
  if (typeof periodEnd === "number" && periodEnd > 0) {
    return new Date(periodEnd * 1000);
  }
  return null;
}

export function getCustomerId(
  customer: string | Stripe.Customer | Stripe.DeletedCustomer | null
): string | null {
  if (customer === null) {
    return null;
  }
  if (typeof customer === "string") {
    return customer;
  }
  return customer.id;
}

const FALLBACK_GRANT_WINDOW_MS = 30 * 24 * 60 * 60 * 1000;

export function resolveGrantExpiry(periodEnd: Date | null): Date {
  if (periodEnd !== null) {
    return periodEnd;
  }
  return new Date(Date.now() + FALLBACK_GRANT_WINDOW_MS);
}
