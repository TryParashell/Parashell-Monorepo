import type Stripe from "stripe";
import { getStripe } from "@/lib/stripe";
import { getPlanByStripePriceId, type Plan } from "@/lib/plans";

export type SubscriptionState = {
  planSlug: Plan["slug"];
  status: Stripe.Subscription.Status | null;
  isActive: boolean;
  currentPeriodEnd: Date | null;
  cancelAtPeriodEnd: boolean;
  subscriptionId: string | null;
};

const FREE_STATE: SubscriptionState = {
  planSlug: "free",
  status: null,
  isActive: false,
  currentPeriodEnd: null,
  cancelAtPeriodEnd: false,
  subscriptionId: null,
};

export function cycleIdFor(subscription: SubscriptionState): string | null {
  if (!subscription.subscriptionId) {
    return null;
  }
  return `${subscription.subscriptionId}:${
    subscription.currentPeriodEnd
      ? subscription.currentPeriodEnd.toISOString()
      : "none"
  }`;
}

function resolvePlanSlug(subscription: Stripe.Subscription): Plan["slug"] {
  for (const item of subscription.items.data) {
    const plan = getPlanByStripePriceId(item.price.id);
    if (plan) {
      return plan.slug;
    }
  }
  return "free";
}

function resolvePeriodEnd(subscription: Stripe.Subscription): Date | null {
  const periodEnd = subscription.items.data[0]?.current_period_end;
  return typeof periodEnd === "number" && periodEnd > 0
    ? new Date(periodEnd * 1000)
    : null;
}

function pickPrimarySubscription(
  subscriptions: Stripe.Subscription[],
): Stripe.Subscription | null {
  if (subscriptions.length === 0) {
    return null;
  }

  const priority = (status: Stripe.Subscription.Status): number => {
    if (status === "active" || status === "trialing") return 0;
    if (status === "past_due" || status === "unpaid") return 1;
    if (status === "paused" || status === "incomplete") return 2;
    return 3;
  };

  return [...subscriptions].sort((a, b) => {
    const byStatus = priority(a.status) - priority(b.status);
    if (byStatus !== 0) return byStatus;
    return b.created - a.created;
  })[0];
}

export async function getSubscriptionState(
  stripeCustomerId: string | null,
): Promise<SubscriptionState> {
  if (!stripeCustomerId) {
    return FREE_STATE;
  }

  const stripe = await getStripe();

  let subscriptions: Stripe.Subscription[];
  try {
    // Auto-paginate: a customer with a long churn history can accumulate more
    // than one page of subscription records (canceled/expired ones count too),
    // and reading only the first page can miss the active subscription on a
    // later page — mispricing or hard-blocking a paying customer. Iterate every
    // page like the reconciliation path does.
    subscriptions = [];
    for await (const subscription of stripe.subscriptions.list({
      customer: stripeCustomerId,
      status: "all",
      limit: 100,
    })) {
      subscriptions.push(subscription);
    }
  } catch (err) {
    console.error(
      `[subscription] Failed to list subscriptions for ${stripeCustomerId}:`,
      err instanceof Error ? err.message : err,
    );
    return FREE_STATE;
  }

  const relevant = subscriptions.filter(
    (sub) => sub.status !== "canceled" && sub.status !== "incomplete_expired",
  );

  const subscription = pickPrimarySubscription(relevant);
  if (!subscription) {
    return FREE_STATE;
  }

  const isActive =
    subscription.status === "active" || subscription.status === "trialing";

  return {
    planSlug: resolvePlanSlug(subscription),
    status: subscription.status,
    isActive,
    currentPeriodEnd: resolvePeriodEnd(subscription),
    cancelAtPeriodEnd: subscription.cancel_at_period_end,
    subscriptionId: subscription.id,
  };
}
