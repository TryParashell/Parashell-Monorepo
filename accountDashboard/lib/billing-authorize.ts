import { getUserByWorkosId } from "@/lib/user";
import { getSubscriptionState, cycleIdFor } from "@/lib/subscription";
import { getCreditBalance } from "@/lib/credits";
import { getPlanBySlug, planAllowsOverages } from "@/lib/plans";
import { getCreditMarkup } from "@/lib/pricing-markup";
import { getOverageTotalMicros, microsToUsd } from "@/lib/ledger";
import { resolveEffectiveOverageCap } from "@/lib/overage-caps";
import {
  evaluateDelinquency,
  listOpenThresholdInvoices,
} from "@/lib/delinquency";

const BALANCE_EPSILON_USD = 0.000001;

export type BillingDecision = {
  allowed: boolean;
  reason:
    | "credits"
    | "overage"
    | "spend_limit"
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
  isDelinquent: boolean;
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

  const cap = resolveEffectiveOverageCap({
    planSlug: subscription.planSlug,
    userLimitMicros: dbUser?.monthlyOverageLimitMicros ?? null,
  });
  const overageLimitUsd = cap.effectiveCapUsd > 0 ? cap.effectiveCapUsd : null;

  let overageUsedUsd = 0;
  if (stripeCustomerId) {
    overageUsedUsd = microsToUsd(
      await getOverageTotalMicros(stripeCustomerId, cycleId),
    );
  }

  const overageRemainingUsd =
    overageLimitUsd !== null
      ? Math.max(overageLimitUsd - overageUsedUsd, 0)
      : null;

  const spendLimitReached =
    overageRemainingUsd !== null && overageRemainingUsd <= BALANCE_EPSILON_USD;

  let isDelinquent = false;
  if (stripeCustomerId && overagesAllowed) {
    const openThresholdInvoices =
      await listOpenThresholdInvoices(stripeCustomerId);
    isDelinquent = evaluateDelinquency({
      subscriptionStatus: subscription.status,
      openThresholdInvoices,
    }).isDelinquent;
  } else if (
    subscription.status === "past_due" ||
    subscription.status === "unpaid"
  ) {
    isDelinquent = true;
  }

  const overagesEnabled =
    overagesAllowed && !spendLimitReached && !isDelinquent;

  const hasCredits = balanceUsd > BALANCE_EPSILON_USD;
  const allowed = hasCredits || overagesEnabled;

  let reason: BillingDecision["reason"];
  if (!stripeCustomerId) {
    reason = hasCredits ? "credits" : "no_account";
  } else if (hasCredits) {
    reason = "credits";
  } else if (overagesEnabled) {
    reason = "overage";
  } else if (overagesAllowed && isDelinquent) {
    reason = "delinquent";
  } else if (overagesAllowed && spendLimitReached) {
    reason = "spend_limit";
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
    isDelinquent,
    currency: "usd",
    stripeCustomerId,
    cycleId,
  };
}
