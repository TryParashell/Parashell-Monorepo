import { getStripe } from "@/lib/stripe";
import { getDb } from "@/lib/db";
import { users } from "@/lib/schema";
import { eq } from "drizzle-orm";

export async function ensureStripeCustomer(user: {
  workosId: string;
  email: string;
  stripeCustomerId: string | null;
  firstName?: string | null;
  lastName?: string | null;
  country?: string | null;
}): Promise<string | null> {
  if (user.stripeCustomerId) {
    return user.stripeCustomerId;
  }

  const name = [user.firstName, user.lastName]
    .filter((part): part is string => Boolean(part && part.trim()))
    .join(" ")
    .trim();

  const stripe = await getStripe();
  const db = await getDb();

  let stripeCustomerId: string;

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
          ...(name ? { name } : {}),
          ...(user.country
            ? { address: { country: user.country } }
            : {}),
          metadata: {
            workos_id: user.workosId,
          },
        },
        {
          idempotencyKey: `create_customer_${user.workosId}`,
        },
      );
      stripeCustomerId = customer.id;
    }
  } catch (err) {
    console.error(
      `[provisioning] Failed to create/find Stripe customer for user ${user.workosId}:`,
      err instanceof Error ? err.message : err,
    );
    return null;
  }

  await db
    .update(users)
    .set({ stripeCustomerId, updatedAt: new Date() })
    .where(eq(users.workosId, user.workosId));

  return stripeCustomerId;
}
