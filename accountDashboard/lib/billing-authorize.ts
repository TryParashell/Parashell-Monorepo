import { getUserByWorkosId } from "@/lib/user";
import { getSubscriptionState, cycleIdFor } from "@/lib/subscription";
import { getCreditBalance } from "@/lib/credits";
import { getPlanBySlug, planAllowsOverages } from "@/lib/plans";
import { getCreditMarkup } from "@/lib/pricing-markup";
import { getUnsettledOverageMicros, microsToUsd } from "@/lib/ledger";
import { getEffectiveOverageLimitUsd } from "@/lib/overage-policy";
import { hasOpenSettlement } from "@/lib/overage-settlements";

const BALANCE_EPSILON_USD = 0.000001;

export type BillingDecision = {
  allowed: boolean;
  reason:
    | "credits"
    | "overage"
    | "spend_limit"
    | "settlement_due"
    | "delinquent"
    | "exhausted"
    | "no_account";
  balanceUsd: number;
  overagesEnabled: boolean;
  overageLimitUsd: number | null;
  overageUsedUsd: number;
  overageRemainingUsd: number | null;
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

  const overagesAllowed = Boolean(
    dbUser?.overagesEnabled &&
    subscription.isActive &&
    planAllowsOverages(subscription.planSlug),
  );

  const configuredLimitMicros = dbUser?.monthlyOverageLimitMicros ?? null;
  const configuredLimitUsd =
    configuredLimitMicros !== null ? microsToUsd(configuredLimitMicros) : null;
  const overageLimitUsd = getEffectiveOverageLimitUsd(
    subscription.planSlug,
    configuredLimitUsd,
  );

  let overageUsedUsd = 0;
  if (stripeCustomerId) {
    overageUsedUsd = microsToUsd(
      await getUnsettledOverageMicros(stripeCustomerId, cycleId),
    );
  }

  const settlementDue = stripeCustomerId
    ? await hasOpenSettlement(stripeCustomerId)
    : false;

  const overageRemainingUsd =
    overageLimitUsd !== null
      ? Math.max(overageLimitUsd - overageUsedUsd, 0)
      : null;

  const spendLimitReached =
    overageRemainingUsd !== null && overageRemainingUsd <= BALANCE_EPSILON_USD;

  const overagesEnabled = overagesAllowed && !spendLimitReached;

  const isDelinquent =
    subscription.status === "past_due" || subscription.status === "unpaid";
  const creditsSuspended = subscription.status === "unpaid";
  const hasCredits = !creditsSuspended && balanceUsd > BALANCE_EPSILON_USD;
  const allowed = !settlementDue && (hasCredits || overagesEnabled);

  let reason: BillingDecision["reason"];
  if (settlementDue) {
    reason = "settlement_due";
  } else if (!stripeCustomerId) {
    reason = hasCredits ? "credits" : "no_account";
  } else if (hasCredits) {
    reason = "credits";
  } else if (overagesEnabled) {
    reason = "overage";
  } else if (overagesAllowed && spendLimitReached) {
    reason = "spend_limit";
  } else if (isDelinquent) {
    reason = "delinquent";
  } else {
    reason = "exhausted";
  }

  return {
    allowed,
    reason,
    balanceUsd,
    overagesEnabled,
    overageLimitUsd,
    overageUsedUsd,
    overageRemainingUsd,
    creditMarkup: getCreditMarkup(),
    planSlug: subscription.planSlug,
    planName: plan?.name ?? "Hobby",
    isActive: subscription.isActive,
    currency: "usd",
    stripeCustomerId,
    cycleId,
  };
}
