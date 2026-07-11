import { getUserByWorkosId } from "@/lib/user";
import { getSubscriptionState } from "@/lib/subscription";
import { getCreditBalance } from "@/lib/credits";
import { getPlanBySlug, planAllowsOverages } from "@/lib/plans";

const BALANCE_EPSILON_USD = 0.000001;

export type BillingDecision = {
  allowed: boolean;
  reason: "credits" | "overage" | "exhausted" | "no_account";
  balanceUsd: number;
  overagesEnabled: boolean;
  planSlug: string;
  planName: string;
  isActive: boolean;
  currency: "usd";
  stripeCustomerId: string | null;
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

  const overagesEnabled = Boolean(
    dbUser?.overagesEnabled &&
    subscription.isActive &&
    planAllowsOverages(subscription.planSlug),
  );

  const hasCredits = balanceUsd > BALANCE_EPSILON_USD;
  const allowed = hasCredits || overagesEnabled;

  let reason: BillingDecision["reason"];
  if (!stripeCustomerId) {
    reason = hasCredits ? "credits" : "no_account";
  } else if (hasCredits) {
    reason = "credits";
  } else if (overagesEnabled) {
    reason = "overage";
  } else {
    reason = "exhausted";
  }

  return {
    allowed,
    reason,
    balanceUsd,
    overagesEnabled,
    planSlug: subscription.planSlug,
    planName: plan?.name ?? "Hobby",
    isActive: subscription.isActive,
    currency: "usd",
    stripeCustomerId,
  };
}
