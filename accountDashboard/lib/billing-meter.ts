import { getStripe } from "@/lib/stripe";
import { STRIPE_OVERAGE_PRICE_ID } from "@/lib/plans";

const CUSTOMER_PAYLOAD_KEY = "stripe_customer_id";
const VALUE_PAYLOAD_KEY = "value";
const DEFAULT_METER_UNITS_PER_USD = 1_000_000;

let cachedEventName: string | null = null;

export type ReportUsageResult = {
  reported: boolean;
  units: number;
};

export function getMeterUnitsPerUsd(): number {
  const raw = process.env.STRIPE_METER_UNITS_PER_USD;
  if (raw === undefined || raw.trim().length === 0) {
    return DEFAULT_METER_UNITS_PER_USD;
  }
  const parsed = Number(raw);
  if (!Number.isFinite(parsed) || parsed < 1) {
    return DEFAULT_METER_UNITS_PER_USD;
  }
  return Math.floor(parsed);
}

export function usdToMeterUnits(amountUsd: number): number {
  if (!Number.isFinite(amountUsd) || amountUsd <= 0) {
    return 0;
  }
  return Math.round(amountUsd * getMeterUnitsPerUsd());
}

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

export async function reportUsage(params: {
  stripeCustomerId: string;
  amountUsd: number;
  idempotencyKey: string;
}): Promise<ReportUsageResult> {
  const { stripeCustomerId, amountUsd, idempotencyKey } = params;

  const units = usdToMeterUnits(amountUsd);
  if (units <= 0) {
    return { reported: false, units: 0 };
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
      [VALUE_PAYLOAD_KEY]: String(units),
    },
  });

  return { reported: true, units };
}

export async function cancelMeterEvents(identifiers: string[]): Promise<void> {
  if (identifiers.length === 0) {
    return;
  }

  const [stripe, eventName] = await Promise.all([
    getStripe(),
    resolveOverageMeterEventName(),
  ]);

  await Promise.all(
    identifiers.map(async (identifier) => {
      try {
        await stripe.billing.meterEventAdjustments.create({
          event_name: eventName,
          type: "cancel",
          cancel: { identifier },
        });
      } catch (err) {
        console.error(
          `[billing-meter] Failed to cancel meter event ${identifier}:`,
          err instanceof Error ? err.message : err,
        );
      }
    }),
  );
}
