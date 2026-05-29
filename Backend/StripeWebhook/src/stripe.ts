import Stripe from "stripe";
import { loadConfig } from "./config.js";

let stripeInstance: Stripe | null = null;

export function getStripe(): Stripe {
  if (stripeInstance !== null) {
    return stripeInstance;
  }

  const config = loadConfig();
  stripeInstance = new Stripe(config.stripeSecretKey, {
    typescript: true,
    timeout: 20_000,
    maxNetworkRetries: 2,
    appInfo: {
      name: "parashell-stripe-webhook",
      version: "1.0.0",
    },
  });

  return stripeInstance;
}

export function resetStripeCache(): void {
  stripeInstance = null;
}
