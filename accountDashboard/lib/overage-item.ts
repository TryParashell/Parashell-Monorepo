import { getStripe } from "@/lib/stripe";
import { STRIPE_OVERAGE_PRICE_ID, type Plan } from "@/lib/plans";
import { getMeterUnitsPerUsd } from "@/lib/billing-meter";
import { getSoftInvoiceThresholdUnits } from "@/lib/overage-policy";

export async function ensureOverageItem(
  subscriptionId: string,
  planSlug: Plan["slug"],
  configuredLimitUsd: number | null,
): Promise<boolean> {
  if (!STRIPE_OVERAGE_PRICE_ID || !subscriptionId) {
    return false;
  }

  const usageGte = getSoftInvoiceThresholdUnits(
    planSlug,
    configuredLimitUsd,
    getMeterUnitsPerUsd(),
  );
  if (usageGte <= 0) {
    return false;
  }

  const stripe = await getStripe();
  const subscription = await stripe.subscriptions.retrieve(subscriptionId);

  const existing = subscription.items.data.find(
    (item) => item.price.id === STRIPE_OVERAGE_PRICE_ID,
  );
  if (existing) {
    if (existing.billing_thresholds?.usage_gte !== usageGte) {
      await stripe.subscriptionItems.update(
        existing.id,
        {
          billing_thresholds: { usage_gte: usageGte },
          proration_behavior: "none",
        },
        {
          idempotencyKey: `overage_threshold_${existing.id}_${usageGte}`,
        },
      );
    }
    return true;
  }

  await stripe.subscriptionItems.create(
    {
      subscription: subscriptionId,
      price: STRIPE_OVERAGE_PRICE_ID,
      billing_thresholds: { usage_gte: usageGte },
      proration_behavior: "none",
    },
    {
      idempotencyKey: `overage_item_${subscriptionId}_${planSlug}`,
    },
  );
  return true;
}
