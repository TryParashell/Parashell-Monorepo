import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";
import { withAuth } from "@workos-inc/authkit-nextjs";
import { getStripe } from "@/lib/stripe";
import { getUserByWorkosId, setUserStripeCustomerId } from "@/lib/user";
import { getSubscriptionState } from "@/lib/subscription";
import { PLANS, STRIPE_OVERAGE_PRICE_ID } from "@/lib/plans";
import { voidActiveGrants } from "@/lib/credits";

export async function GET(request: NextRequest) {
  const { user } = await withAuth({ ensureSignedIn: true });
  const dbUser = await getUserByWorkosId(user.id);

  if (!dbUser) {
    return NextResponse.json({ error: "User not found" }, { status: 404 });
  }

  const appUrl = process.env.APP_URL;
  if (!appUrl) {
    return NextResponse.json(
      { error: "APP_URL is not configured" },
      { status: 500 }
    );
  }

  const priceId = request.nextUrl.searchParams.get("priceId");
  if (!priceId || typeof priceId !== "string" || priceId.length > 255) {
    return NextResponse.json(
      { error: "priceId query parameter is required" },
      { status: 400 }
    );
  }

  const plan = PLANS.find((p) => p.stripePriceId === priceId);
  if (!plan) {
    return NextResponse.json(
      { error: "Invalid price ID" },
      { status: 400 }
    );
  }

  const isOnboarding = !dbUser.onboardingCompletedAt;
  const subscription = await getSubscriptionState(dbUser.stripeCustomerId);

  if (subscription.isActive && subscription.planSlug !== "free") {
    return NextResponse.redirect(
      `${appUrl}/dashboard/billing?error=already_subscribed`
    );
  }

  const stripe = await getStripe();
  let stripeCustomerId = dbUser.stripeCustomerId;

  if (
    subscription.isActive &&
    subscription.planSlug === "free" &&
    subscription.subscriptionId &&
    stripeCustomerId
  ) {
    try {
      await stripe.subscriptions.cancel(subscription.subscriptionId);
      await voidActiveGrants(stripeCustomerId);
    } catch (err) {
      console.error(
        `[checkout] Failed to cancel free subscription for user ${dbUser.id}:`,
        err instanceof Error ? err.message : err
      );
      return NextResponse.json(
        { error: "Failed to process subscription change" },
        { status: 500 }
      );
    }
  }

  if (!stripeCustomerId) {
    try {
      const customer = await stripe.customers.create({
        email: dbUser.email,
        metadata: {
          workos_id: dbUser.workosId,
          user_id: dbUser.id,
        },
      });
      stripeCustomerId = customer.id;
      await setUserStripeCustomerId(dbUser.workosId, stripeCustomerId);
    } catch (err) {
      console.error(
        `[checkout] Failed to create Stripe customer for user ${dbUser.id}:`,
        err instanceof Error ? err.message : err
      );
      return NextResponse.json(
        { error: "Failed to create billing account" },
        { status: 500 }
      );
    }
  }

  const lineItems: Array<{ price: string; quantity?: number }> = [
    { price: plan.stripePriceId, quantity: 1 },
  ];

  if (STRIPE_OVERAGE_PRICE_ID && plan.slug !== "free") {
    lineItems.push({ price: STRIPE_OVERAGE_PRICE_ID });
  }

  const successUrl = isOnboarding
    ? `${appUrl}/onboarding/finalize`
    : `${appUrl}/dashboard/billing?success=true`;
  const cancelUrl = isOnboarding
    ? `${appUrl}/onboarding?canceled=true`
    : `${appUrl}/dashboard/billing?canceled=true`;

  const idempotencyKey = `checkout_${dbUser.id}_${plan.slug}`;

  let session;
  try {
    session = await stripe.checkout.sessions.create(
      {
        customer: stripeCustomerId,
        mode: "subscription",
        line_items: lineItems,
        payment_method_collection: "always",
        success_url: successUrl,
        cancel_url: cancelUrl,
        subscription_data: {
          metadata: {
            workos_id: dbUser.workosId,
            user_id: dbUser.id,
          },
        },
      },
      {
        idempotencyKey,
      }
    );
  } catch (err) {
    console.error(
      `[checkout] Failed to create checkout session for user ${dbUser.id}:`,
      err instanceof Error ? err.message : err
    );
    return NextResponse.json(
      { error: "Failed to create checkout session" },
      { status: 500 }
    );
  }

  if (!session.url) {
    return NextResponse.json(
      { error: "Failed to create checkout session" },
      { status: 500 }
    );
  }

  return NextResponse.redirect(session.url);
}
