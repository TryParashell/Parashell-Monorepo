import type Stripe from "stripe";
import { getStripe } from "@/lib/stripe";

export type DelinquencyState = {
  isDelinquent: boolean;
  reason: "none" | "past_due_subscription" | "unpaid_threshold_invoice";
  openThresholdInvoiceCount: number;
  pastDueUsd: number;
};

const DELINQUENT_SUBSCRIPTION_STATUSES = new Set<Stripe.Subscription.Status>([
  "past_due",
  "unpaid",
]);

const THRESHOLD_INVOICE_METADATA_KEY = "parashell_overage_threshold";

export function isThresholdInvoice(invoice: Stripe.Invoice): boolean {
  return invoice.metadata?.[THRESHOLD_INVOICE_METADATA_KEY] !== undefined;
}

export function evaluateDelinquency(params: {
  subscriptionStatus: Stripe.Subscription.Status | null;
  openThresholdInvoices: Array<Pick<Stripe.Invoice, "amount_due" | "status">>;
}): DelinquencyState {
  const openUnpaid = params.openThresholdInvoices.filter(
    (invoice) => invoice.status === "open" || invoice.status === "uncollectible",
  );

  const pastDueUsd =
    openUnpaid.reduce((sum, invoice) => sum + (invoice.amount_due ?? 0), 0) /
    100;

  if (openUnpaid.length > 0) {
    return {
      isDelinquent: true,
      reason: "unpaid_threshold_invoice",
      openThresholdInvoiceCount: openUnpaid.length,
      pastDueUsd,
    };
  }

  if (
    params.subscriptionStatus !== null &&
    DELINQUENT_SUBSCRIPTION_STATUSES.has(params.subscriptionStatus)
  ) {
    return {
      isDelinquent: true,
      reason: "past_due_subscription",
      openThresholdInvoiceCount: 0,
      pastDueUsd: 0,
    };
  }

  return {
    isDelinquent: false,
    reason: "none",
    openThresholdInvoiceCount: 0,
    pastDueUsd: 0,
  };
}

export { THRESHOLD_INVOICE_METADATA_KEY };

export async function listOpenThresholdInvoices(
  stripeCustomerId: string,
): Promise<Stripe.Invoice[]> {
  if (!stripeCustomerId) {
    return [];
  }
  const stripe = await getStripe();
  const open: Stripe.Invoice[] = [];
  try {
    for await (const invoice of stripe.invoices.list({
      customer: stripeCustomerId,
      status: "open",
      limit: 100,
    })) {
      if (isThresholdInvoice(invoice)) {
        open.push(invoice);
      }
    }
  } catch (err) {
    console.error(
      `[delinquency] Failed to list invoices for ${stripeCustomerId}:`,
      err instanceof Error ? err.message : err,
    );
    return [];
  }
  return open;
}
