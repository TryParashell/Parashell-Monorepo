import Stripe from "stripe";
import { getSecret, isDopplerConfigured } from "@/lib/doppler";

let stripeInstance: Stripe | null = null;

function createStripeClient(secretKey: string): Stripe {
  return new Stripe(secretKey, {
    // @ts-expect-error -- using a newer API version than the SDK's bundled types
    apiVersion: "2026-04-22.dahlia",
    typescript: true,
    timeout: 30_000,
    maxNetworkRetries: 2,
  });
}

export async function getStripe(): Promise<Stripe> {
  if (stripeInstance) {
    return stripeInstance;
  }

  const secretKey = isDopplerConfigured()
    ? await getSecret("STRIPE_SECRET_KEY")
    : process.env.STRIPE_SECRET_KEY;

  if (!secretKey) {
    throw new Error("STRIPE_SECRET_KEY is not set in Doppler or environment");
  }

  stripeInstance = createStripeClient(secretKey);
  return stripeInstance;
}
