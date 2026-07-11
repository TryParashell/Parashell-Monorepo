import { getStripe } from "@/lib/stripe";
import { STRIPE_OVERAGE_PRICE_ID } from "@/lib/plans";

export async function ensureOverageItem(
  subscriptionId: string,
): Promise<boolean> {
  if (!STRIPE_OVERAGE_PRICE_ID || !subscriptionId) {
    return false;
  }

  const stripe = await getStripe();
  const subscription = await stripe.subscriptions.retrieve(subscriptionId);

  const existing = subscription.items.data.find(
    (item) => item.price.id === STRIPE_OVERAGE_PRICE_ID,
  );
  if (existing) {
    return true;
  }

  await stripe.subscriptionItems.create({
    subscription: subscriptionId,
    price: STRIPE_OVERAGE_PRICE_ID,
  });
  return true;
}
