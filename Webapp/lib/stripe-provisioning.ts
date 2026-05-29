import { getStripe } from "@/lib/stripe";
import { getDb } from "@/lib/db";
import { users } from "@/lib/schema";
import { eq } from "drizzle-orm";
import { getPlanBySlug } from "@/lib/plans";

export async function ensureStripeCustomerAndSubscription(user: {
  id: string;
  workosId: string;
  email: string;
  stripeCustomerId: string | null;
  subscriptionId: string | null;
}): Promise<void> {
  if (user.stripeCustomerId && user.subscriptionId) {
    return;
  }

  const stripe = await getStripe();
  const db = await getDb();

  let stripeCustomerId = user.stripeCustomerId;

  if (!stripeCustomerId) {
    try {
      const existing = await stripe.customers.list({
        email: user.email,
        limit: 1,
      });

      if (existing.data.length > 0) {
        stripeCustomerId = existing.data[0].id;
      } else {
        const customer = await stripe.customers.create(
          {
            email: user.email,
            metadata: {
              workos_id: user.workosId,
              user_id: user.id,
            },
          },
          {
            idempotencyKey: `create_customer_${user.id}`,
          }
        );
        stripeCustomerId = customer.id;
      }
    } catch (err) {
      console.error(
        `[provisioning] Failed to create/find Stripe customer for user ${user.id}:`,
        err instanceof Error ? err.message : err
      );
      return;
    }

    await db
      .update(users)
      .set({ stripeCustomerId, updatedAt: new Date() })
      .where(eq(users.id, user.id));
  }

  if (!user.subscriptionId) {
    try {
      const existingSubs = await stripe.subscriptions.list({
        customer: stripeCustomerId,
        status: "active",
        limit: 1,
      });

      if (existingSubs.data.length > 0) {
        const sub = existingSubs.data[0];
        const periodEnd = sub.items.data[0]?.current_period_end;

        await db
          .update(users)
          .set({
            subscriptionId: sub.id,
            subscriptionStatus: sub.status,
            currentPeriodEnd: periodEnd
              ? new Date(periodEnd * 1000)
              : null,
            updatedAt: new Date(),
          })
          .where(eq(users.id, user.id));
        return;
      }
    } catch (err) {
      console.error(
        `[provisioning] Failed to list subscriptions for customer ${stripeCustomerId}:`,
        err instanceof Error ? err.message : err
      );
      return;
    }

    const freePlan = getPlanBySlug("free");
    if (!freePlan?.stripePriceId) {
      console.warn(
        "[provisioning] Free plan has no stripePriceId configured, skipping subscription creation"
      );
      return;
    }

    try {
      const subscription = await stripe.subscriptions.create(
        {
          customer: stripeCustomerId,
          items: [{ price: freePlan.stripePriceId }],
          metadata: {
            workos_id: user.workosId,
            user_id: user.id,
          },
        },
        {
          idempotencyKey: `create_free_sub_${user.id}`,
        }
      );

      const periodEnd = subscription.items.data[0]?.current_period_end;

      await db
        .update(users)
        .set({
          subscriptionId: subscription.id,
          subscriptionStatus: subscription.status,
          planName: "free",
          currentPeriodEnd: periodEnd
            ? new Date(periodEnd * 1000)
            : null,
          updatedAt: new Date(),
        })
        .where(eq(users.id, user.id));
    } catch (err) {
      console.error(
        `[provisioning] Failed to create free subscription for customer ${stripeCustomerId}:`,
        err instanceof Error ? err.message : err
      );
    }
  }
}
