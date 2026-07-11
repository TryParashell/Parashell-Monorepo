import { getStripe } from "@/lib/stripe";
import { STRIPE_OVERAGE_PRICE_ID } from "@/lib/plans";

const CUSTOMER_PAYLOAD_KEY = "stripe_customer_id";
const VALUE_PAYLOAD_KEY = "value";

let cachedEventName: string | null = null;

export type ReportUsageResult = {
  reported: boolean;
  cents: number;
};

async function resolveOverageMeterEventName(): Promise<string> {
  const explicit = process.env.STRIPE_OVERAGE_METER_EVENT_NAME?.trim();
  if (explicit) {
    return explicit;
  }

  if (cachedEventName) {
    return cachedEventName;
  }

  if (!STRIPE_OVERAGE_PRICE_ID) {
    throw new Error("STRIPE_OVERAGE_PRICE_ID is not configured");
  }

  const stripe = await getStripe();
  const price = await stripe.prices.retrieve(STRIPE_OVERAGE_PRICE_ID);
  const meterId =
    typeof price.recurring?.meter === "string" ? price.recurring.meter : null;

  if (!meterId) {
    throw new Error(
      "Overage price has no billing meter attached; set STRIPE_OVERAGE_METER_EVENT_NAME",
    );
  }

  const meter = await stripe.billing.meters.retrieve(meterId);
  const eventName = meter.event_name;
  if (!eventName) {
    throw new Error("Overage billing meter has no event_name");
  }

  cachedEventName = eventName;
  return eventName;
}

export function usdToCents(amountUsd: number): number {
  if (!Number.isFinite(amountUsd) || amountUsd <= 0) {
    return 0;
  }
  return Math.round(amountUsd * 100);
}

export async function reportUsage(params: {
  stripeCustomerId: string;
  amountUsd: number;
  idempotencyKey: string;
}): Promise<ReportUsageResult> {
  const { stripeCustomerId, amountUsd, idempotencyKey } = params;

  const cents = usdToCents(amountUsd);
  if (cents <= 0) {
    return { reported: false, cents: 0 };
  }

  if (!idempotencyKey) {
    throw new Error("idempotencyKey is required to report usage");
  }

  const stripe = await getStripe();
  const eventName = await resolveOverageMeterEventName();

  await stripe.billing.meterEvents.create({
    event_name: eventName,
    identifier: idempotencyKey,
    payload: {
      [CUSTOMER_PAYLOAD_KEY]: stripeCustomerId,
      [VALUE_PAYLOAD_KEY]: String(cents),
    },
  });

  return { reported: true, cents };
}
