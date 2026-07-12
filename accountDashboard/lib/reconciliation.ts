import { getStripe } from "@/lib/stripe";
import { STRIPE_OVERAGE_PRICE_ID } from "@/lib/plans";
import { getMeterUnitsPerUsd } from "@/lib/billing-meter";
import { getOverageTotalMicros, microsToUsd, MICROS_PER_USD } from "@/lib/ledger";

const DEFAULT_TOLERANCE_USD = 0.01;

export type ReconciliationResult = {
  stripeCustomerId: string;
  ledgerOverageUsd: number;
  stripeMeteredUsd: number;
  differenceUsd: number;
  withinTolerance: boolean;
  toleranceUsd: number;
};

function reconciliationToleranceUsd(): number {
  const raw = process.env.BILLING_RECONCILIATION_TOLERANCE_USD;
  if (raw === undefined || raw.trim().length === 0) {
    return DEFAULT_TOLERANCE_USD;
  }
  const parsed = Number(raw);
  if (!Number.isFinite(parsed) || parsed < 0) {
    return DEFAULT_TOLERANCE_USD;
  }
  return parsed;
}

async function resolveOverageMeterId(): Promise<string | null> {
  if (!STRIPE_OVERAGE_PRICE_ID) {
    return null;
  }
  const stripe = await getStripe();
  const price = await stripe.prices.retrieve(STRIPE_OVERAGE_PRICE_ID);
  return typeof price.recurring?.meter === "string"
    ? price.recurring.meter
    : null;
}

/**
 * Compare the ledger's recorded overage (what we intend to bill) against what
 * Stripe actually metered for a customer over a window. Any drift beyond the
 * tolerance is surfaced so it can be alerted on — this is real money, so the
 * two systems must never silently diverge.
 */
export async function reconcileCustomerOverage(params: {
  stripeCustomerId: string;
  startTime: number;
  endTime: number;
  cycleId?: string | null;
}): Promise<ReconciliationResult> {
  const { stripeCustomerId, startTime, endTime } = params;
  const toleranceUsd = reconciliationToleranceUsd();

  const ledgerOverageMicros = await getOverageTotalMicros(
    stripeCustomerId,
    params.cycleId ?? null,
  );
  const ledgerOverageUsd = microsToUsd(ledgerOverageMicros);

  let stripeMeteredUsd = 0;
  const meterId = await resolveOverageMeterId();
  if (meterId) {
    const stripe = await getStripe();
    // `listEventSummaries` is paginated; iterate every page (Stripe's async
    // auto-pagination) so a customer with more summary rows than one page is
    // not undercounted, which would otherwise report false drift.
    let totalUnits = 0;
    for await (const summary of stripe.billing.meters.listEventSummaries(
      meterId,
      {
        customer: stripeCustomerId,
        start_time: startTime,
        end_time: endTime,
      },
    )) {
      totalUnits += summary.aggregated_value ?? 0;
    }
    stripeMeteredUsd = totalUnits / getMeterUnitsPerUsd();
  }

  const differenceUsd =
    Math.round((ledgerOverageUsd - stripeMeteredUsd) * MICROS_PER_USD) /
    MICROS_PER_USD;

  return {
    stripeCustomerId,
    ledgerOverageUsd,
    stripeMeteredUsd,
    differenceUsd,
    withinTolerance: Math.abs(differenceUsd) <= toleranceUsd,
    toleranceUsd,
  };
}
