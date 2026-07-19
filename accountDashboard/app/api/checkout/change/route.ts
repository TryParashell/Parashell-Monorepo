import { enforceUserRateLimit } from "@/lib/rate-limit";
import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";
import { withAuth } from "@workos-inc/authkit-nextjs";
import { getStripe } from "@/lib/stripe";
import { getUserByWorkosId } from "@/lib/user";
import { getSubscriptionState } from "@/lib/subscription";
import { PLANS } from "@/lib/plans";
import { ensureOverageItem } from "@/lib/overage-item";
import { microsToUsd } from "@/lib/ledger";

const PLAN_ORDER = ["free", "pro", "power", "ultra"];

export async function GET(request: NextRequest) {
  const { user } = await withAuth({ ensureSignedIn: true });
  const rateLimitResponse = await enforceUserRateLimit(user.id);
  if (rateLimitResponse) return rateLimitResponse;
  const dbUser = await getUserByWorkosId(user.id);

  if (!dbUser) {
    return NextResponse.json({ error: "User not found" }, { status: 404 });
  }

  const appUrl = process.env.APP_URL;
  if (!appUrl) {
    return NextResponse.json(
      { error: "APP_URL is not configured" },
      { status: 500 },
    );
  }

  const billingUrl = `${appUrl}/dashboard/billing`;

  const priceId = request.nextUrl.searchParams.get("priceId");
  if (!priceId || typeof priceId !== "string" || priceId.length > 255) {
    return NextResponse.json(
      { error: "priceId query parameter is required" },
      { status: 400 },
    );
  }

  const targetPlan = PLANS.find((p) => p.stripePriceId === priceId);
  if (!targetPlan) {
    return NextResponse.json({ error: "Invalid price ID" }, { status: 400 });
  }

  const subscription = await getSubscriptionState(dbUser.stripeCustomerId);

  if (targetPlan.slug === subscription.planSlug) {
    return NextResponse.redirect(`${billingUrl}?error=same_plan`);
  }

  if (!dbUser.stripeCustomerId || !subscription.subscriptionId) {
    return NextResponse.redirect(`${billingUrl}?error=no_subscription`);
  }

  if (!subscription.isActive) {
    return NextResponse.redirect(`${billingUrl}?error=subscription_inactive`);
  }

  const currentIndex = PLAN_ORDER.indexOf(subscription.planSlug);
  const targetIndex = PLAN_ORDER.indexOf(targetPlan.slug);
  const isDowngradeToFree = targetPlan.slug === "free";
  const isUpgrade = targetIndex > currentIndex;

  const stripe = await getStripe();

  if (isDowngradeToFree) {
    try {
      await stripe.subscriptions.update(subscription.subscriptionId, {
        cancel_at_period_end: true,
      });
    } catch (err) {
      console.error(
        `[plan-change] Failed to schedule cancellation for user ${user.id}:`,
        err instanceof Error ? err.message : err,
      );
      return NextResponse.json(
        { error: "Failed to process plan change" },
        { status: 500 },
      );
    }

    return NextResponse.redirect(`${billingUrl}?success=downgrade_scheduled`);
  }

  let stripeSubscription;
  try {
    stripeSubscription = await stripe.subscriptions.retrieve(
      subscription.subscriptionId,
    );
  } catch (err) {
    console.error(
      `[plan-change] Failed to retrieve subscription for user ${user.id}:`,
      err instanceof Error ? err.message : err,
    );
    return NextResponse.json(
      { error: "Failed to retrieve subscription" },
      { status: 500 },
    );
  }

  const mainItem = stripeSubscription.items.data.find((item) => {
    const matchedPlan = PLANS.find((p) => p.stripePriceId === item.price.id);
    return !!matchedPlan;
  });

  if (!mainItem) {
    console.error(
      `[plan-change] No matching plan item found on subscription ${subscription.subscriptionId}`,
    );
    return NextResponse.json(
      { error: "Could not identify current plan on subscription" },
      { status: 500 },
    );
  }

  const updateItems: Array<{
    id: string;
    price: string;
    quantity?: number;
  }> = [
    {
      id: mainItem.id,
      price: targetPlan.stripePriceId,
      quantity: 1,
    },
  ];

  try {
    const configuredLimitUsd =
      dbUser.monthlyOverageLimitMicros != null
        ? microsToUsd(dbUser.monthlyOverageLimitMicros)
        : null;
    const overageReady = await ensureOverageItem(
      subscription.subscriptionId,
      targetPlan.slug,
      configuredLimitUsd,
    );
    if (!overageReady) {
      throw new Error("Overage billing is not configured");
    }
  } catch (err) {
    console.error(
      `[plan-change] Failed to configure overage controls for user ${user.id}:`,
      err instanceof Error ? err.message : err,
    );
    return NextResponse.json(
      { error: "Failed to configure overage billing" },
      { status: 500 },
    );
  }

  try {
    await stripe.subscriptions.update(
      subscription.subscriptionId,
      {
        items: updateItems,
        proration_behavior: isUpgrade ? "always_invoice" : "none",
        cancel_at_period_end: false,
      },
      {
        idempotencyKey: `plan_change_${user.id}_${targetPlan.slug}_${mainItem.id}`,
      },
    );
  } catch (err) {
    console.error(
      `[plan-change] Failed to update subscription for user ${user.id}:`,
      err instanceof Error ? err.message : err,
    );
    return NextResponse.json(
      { error: "Failed to process plan change" },
      { status: 500 },
    );
  }

  const successParam = isUpgrade ? "upgraded" : "downgraded";
  return NextResponse.redirect(`${billingUrl}?success=${successParam}`);
}
