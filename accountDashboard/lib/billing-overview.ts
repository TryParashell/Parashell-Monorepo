import type Stripe from "stripe";
import { getStripe } from "@/lib/stripe";
import { getCreditBalance } from "@/lib/credits";
import {
  getSubscriptionState,
  type SubscriptionState,
} from "@/lib/subscription";

export type UpcomingInvoiceLine = {
  id: string;
  description: string;
  amountUsd: number;
};

export type UpcomingInvoice = {
  amountDueUsd: number;
  subtotalUsd: number;
  totalUsd: number;
  currency: string;
  periodEnd: Date | null;
  lines: UpcomingInvoiceLine[];
};

export type BillingOverview = {
  creditBalanceUsd: number;
  subscription: SubscriptionState;
  upcomingInvoice: UpcomingInvoice | null;
};

const PREVIEWABLE_SUBSCRIPTION_STATUSES = new Set<Stripe.Subscription.Status>([
  "active",
  "trialing",
  "past_due",
  "unpaid",
]);

const NOTHING_TO_PREVIEW_CODES = new Set([
  "invoice_upcoming_none",
  "invoice_no_customer_line_items",
  "invoice_no_subscription_line_items",
]);

function centsToUsd(value: number | null | undefined): number {
  return (value ?? 0) / 100;
}

function isNothingToPreview(err: unknown): boolean {
  if (typeof err !== "object" || err === null) {
    return false;
  }
  const candidate = err as { code?: unknown; message?: unknown };
  if (
    typeof candidate.code === "string" &&
    NOTHING_TO_PREVIEW_CODES.has(candidate.code)
  ) {
    return true;
  }
  return (
    typeof candidate.message === "string" &&
    candidate.message.includes("You must provide at least one of")
  );
}

function lineDescription(line: Stripe.InvoiceLineItem): string {
  if (typeof line.description === "string" && line.description.length > 0) {
    return line.description;
  }
  const priceNickname = line.pricing?.price_details?.price;
  if (typeof priceNickname === "string" && priceNickname.length > 0) {
    return priceNickname;
  }
  return "Usage";
}

async function hasPendingInvoiceItems(
  stripe: Stripe,
  stripeCustomerId: string,
): Promise<boolean> {
  const pending = await stripe.invoiceItems.list({
    customer: stripeCustomerId,
    pending: true,
    limit: 1,
  });
  return pending.data.length > 0;
}

export async function getUpcomingInvoice(
  stripeCustomerId: string,
  subscription?: SubscriptionState,
): Promise<UpcomingInvoice | null> {
  const stripe = await getStripe();
  const subscriptionId =
    subscription &&
    subscription.status &&
    PREVIEWABLE_SUBSCRIPTION_STATUSES.has(subscription.status)
      ? subscription.subscriptionId
      : null;

  try {
    if (
      !subscriptionId &&
      !(await hasPendingInvoiceItems(stripe, stripeCustomerId))
    ) {
      return null;
    }

    const preview = await stripe.invoices.createPreview(
      subscriptionId
        ? { customer: stripeCustomerId, subscription: subscriptionId }
        : { customer: stripeCustomerId },
    );

    const lines: UpcomingInvoiceLine[] = preview.lines.data.map(
      (line, index) => ({
        id: line.id ?? `line-${index}`,
        description: lineDescription(line),
        amountUsd: centsToUsd(line.amount),
      }),
    );

    const periodEndSeconds =
      typeof preview.period_end === "number" ? preview.period_end : null;

    return {
      amountDueUsd: centsToUsd(preview.amount_due),
      subtotalUsd: centsToUsd(preview.subtotal),
      totalUsd: centsToUsd(preview.total),
      currency: (preview.currency ?? "usd").toUpperCase(),
      periodEnd: periodEndSeconds ? new Date(periodEndSeconds * 1000) : null,
      lines,
    };
  } catch (err) {
    if (isNothingToPreview(err)) {
      return null;
    }
    console.error(
      `[billing-overview] Failed to preview upcoming invoice for ${stripeCustomerId}:`,
      err instanceof Error ? err.message : err,
    );
    return null;
  }
}

export async function getBillingOverview(params: {
  stripeCustomerId: string | null;
}): Promise<BillingOverview> {
  const { stripeCustomerId } = params;

  const subscription = await getSubscriptionState(stripeCustomerId);

  if (!stripeCustomerId) {
    return {
      creditBalanceUsd: 0,
      subscription,
      upcomingInvoice: null,
    };
  }

  const [creditBalanceUsd, upcomingInvoice] = await Promise.all([
    getCreditBalance(stripeCustomerId),
    getUpcomingInvoice(stripeCustomerId, subscription),
  ]);

  return {
    creditBalanceUsd,
    subscription,
    upcomingInvoice,
  };
}
