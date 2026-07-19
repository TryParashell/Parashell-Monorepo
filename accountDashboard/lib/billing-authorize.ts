import { getUserByWorkosId } from "@/lib/user";
import { getSubscriptionState, cycleIdFor } from "@/lib/subscription";
import { getCreditBalance } from "@/lib/credits";
import { getPlanBySlug } from "@/lib/plans";
import { getCreditMarkup } from "@/lib/pricing-markup";

const BALANCE_EPSILON_USD = 0.000001;

export type BillingDecision = {
  allowed: boolean;
  reason: "credits" | "delinquent" | "exhausted" | "no_account";
  balanceUsd: number;
  creditMarkup: number;
  planSlug: string;
  planName: string;
  isActive: boolean;
  currency: "usd";
  stripeCustomerId: string | null;
  cycleId: string | null;
};

export async function authorizeUsage(
  workosId: string,
): Promise<BillingDecision> {
  const dbUser = await getUserByWorkosId(workosId);
  const stripeCustomerId = dbUser?.stripeCustomerId ?? null;

  const subscription = await getSubscriptionState(stripeCustomerId);
  const plan = getPlanBySlug(subscription.planSlug);

  let balanceUsd = 0;
  if (stripeCustomerId) {
    balanceUsd = await getCreditBalance(stripeCustomerId);
  }

  const cycleId = cycleIdFor(subscription);

  const isDelinquent =
    subscription.status === "past_due" || subscription.status === "unpaid";
  const creditsSuspended = subscription.status === "unpaid";
  const hasCredits = !creditsSuspended && balanceUsd > BALANCE_EPSILON_USD;
  const allowed = hasCredits;

  let reason: BillingDecision["reason"];
  if (!stripeCustomerId) {
    reason = hasCredits ? "credits" : "no_account";
  } else if (hasCredits) {
    reason = "credits";
  } else if (isDelinquent) {
    reason = "delinquent";
  } else {
    reason = "exhausted";
  }

  return {
    allowed,
    reason,
    balanceUsd,
    creditMarkup: getCreditMarkup(),
    planSlug: subscription.planSlug,
    planName: plan?.name ?? "Hobby",
    isActive: subscription.isActive,
    currency: "usd",
    stripeCustomerId,
    cycleId,
  };
}
