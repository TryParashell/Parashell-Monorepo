import { getStripe } from "@/lib/stripe";
import { getOverageMarkup } from "@/lib/pricing-markup";
import {
  getInvoicedThresholds,
  getOverageTotalMicros,
  microsToUsd,
  recordThresholdInvoiced,
} from "@/lib/ledger";
import { resolveEffectiveOverageCap, thresholdsToInvoice } from "@/lib/overage-caps";
import { THRESHOLD_INVOICE_METADATA_KEY } from "@/lib/delinquency";

export type ThresholdInvoiceResult = {
  invoicedThresholds: number[];
  invoiceIds: string[];
  amountInvoicedUsd: number;
};

const NOOP: ThresholdInvoiceResult = {
  invoicedThresholds: [],
  invoiceIds: [],
  amountInvoicedUsd: 0,
};

function usdToCents(usd: number): number {
  return Math.round(usd * 100);
}

export async function maybeIssueThresholdInvoice(params: {
  stripeCustomerId: string;
  planSlug: string;
  userLimitMicros: bigint | null;
  cycleId: string | null;
}): Promise<ThresholdInvoiceResult> {
  const { stripeCustomerId, planSlug, userLimitMicros, cycleId } = params;
  if (!stripeCustomerId) {
    return NOOP;
  }

  const cap = resolveEffectiveOverageCap({ planSlug, userLimitMicros });
  if (cap.effectiveCapUsd <= 0) {
    return NOOP;
  }

  const overageUsedUsd = microsToUsd(
    await getOverageTotalMicros(stripeCustomerId, cycleId),
  ) * getOverageMarkup();

  const alreadyInvoiced = await getInvoicedThresholds(stripeCustomerId, cycleId);
  const pending = thresholdsToInvoice({
    usedUsd: overageUsedUsd,
    capUsd: cap.effectiveCapUsd,
    alreadyInvoicedThresholds: alreadyInvoiced,
  });
  if (pending.length === 0) {
    return NOOP;
  }

  const invoicedTotalUsd = alreadyInvoiced.reduce((max, threshold) => {
    const amount = threshold * cap.effectiveCapUsd;
    return amount > max ? amount : max;
  }, 0);

  const highestPending = pending[pending.length - 1];
  const targetInvoicedUsd = Math.min(
    highestPending * cap.effectiveCapUsd,
    overageUsedUsd,
  );
  const amountToInvoiceUsd = targetInvoicedUsd - invoicedTotalUsd;
  const amountCents = usdToCents(amountToInvoiceUsd);
  if (amountCents <= 0) {
    for (const threshold of pending) {
      await recordThresholdInvoiced({
        stripeCustomerId,
        cycleId,
        threshold,
        invoiceId: null,
        amountUsd: 0,
      });
    }
    return { invoicedThresholds: pending, invoiceIds: [], amountInvoicedUsd: 0 };
  }

  const stripe = await getStripe();
  const invoice = await stripe.invoices.create({
    customer: stripeCustomerId,
    collection_method: "charge_automatically",
    auto_advance: true,
    metadata: {
      [THRESHOLD_INVOICE_METADATA_KEY]: String(highestPending),
      cycle_id: cycleId ?? "none",
    },
  });

  await stripe.invoiceItems.create({
    customer: stripeCustomerId,
    invoice: invoice.id,
    amount: amountCents,
    currency: "usd",
    description: "On-demand usage (interim charge)",
  });

  const finalized = await stripe.invoices.finalizeInvoice(invoice.id as string);

  for (const threshold of pending) {
    await recordThresholdInvoiced({
      stripeCustomerId,
      cycleId,
      threshold,
      invoiceId: finalized.id ?? null,
      amountUsd: amountToInvoiceUsd,
    });
  }

  return {
    invoicedThresholds: pending,
    invoiceIds: finalized.id ? [finalized.id] : [],
    amountInvoicedUsd: amountToInvoiceUsd,
  };
}
