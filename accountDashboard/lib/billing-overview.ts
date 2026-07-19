import type Stripe from "stripe";
import { getStripe } from "@/lib/stripe";
import { getCreditBalance } from "@/lib/credits";
import { getOverageTotalMicros, microsToUsd } from "@/lib/ledger";
import {
  getSubscriptionState,
  cycleIdFor,
  type SubscriptionState,
} from "@/lib/subscription";
import {
  evaluateDelinquency,
  listOpenThresholdInvoices,
  type DelinquencyState,
} from "@/lib/delinquency";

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
  overageUsedUsd: number;
  overageLimitUsd: number | null;
  overageRemainingUsd: number | null;
  overagesEnabled: boolean;
  delinquency: DelinquencyState;
  subscription: SubscriptionState;
  upcomingInvoice: UpcomingInvoice | null;
};

function centsToUsd(value: number | null | undefined): number {
  return (value ?? 0) / 100;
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

export async function getUpcomingInvoice(
  stripeCustomerId: string,
): Promise<UpcomingInvoice | null> {
  const stripe = await getStripe();
  try {
    const preview = await stripe.invoices.createPreview({
      customer: stripeCustomerId,
    });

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
    console.error(
      `[billing-overview] No upcoming invoice for ${stripeCustomerId}:`,
      err instanceof Error ? err.message : err,
    );
    return null;
  }
}

export async function getBillingOverview(params: {
  stripeCustomerId: string | null;
  overagesEnabled: boolean;
  overageLimitMicros: bigint | null;
}): Promise<BillingOverview> {
  const { stripeCustomerId, overagesEnabled, overageLimitMicros } = params;

  const subscription = await getSubscriptionState(stripeCustomerId);

  if (!stripeCustomerId) {
    return {
      creditBalanceUsd: 0,
      overageUsedUsd: 0,
      overageLimitUsd:
        overageLimitMicros !== null ? microsToUsd(overageLimitMicros) : null,
      overageRemainingUsd: null,
      overagesEnabled,
      delinquency: {
        isDelinquent: false,
        reason: "none",
        openThresholdInvoiceCount: 0,
        pastDueUsd: 0,
      },
      subscription,
      upcomingInvoice: null,
    };
  }

  const cycleId = cycleIdFor(subscription);

  const [creditBalanceUsd, overageMicros, upcomingInvoice, openThresholdInvoices] =
    await Promise.all([
      getCreditBalance(stripeCustomerId),
      getOverageTotalMicros(stripeCustomerId, cycleId),
      getUpcomingInvoice(stripeCustomerId),
      listOpenThresholdInvoices(stripeCustomerId),
    ]);

  const delinquency = evaluateDelinquency({
    subscriptionStatus: subscription.status,
    openThresholdInvoices,
  });

  const overageUsedUsd = microsToUsd(overageMicros);
  const overageLimitUsd =
    overageLimitMicros !== null ? microsToUsd(overageLimitMicros) : null;
  const overageRemainingUsd =
    overageLimitUsd !== null
      ? Math.max(overageLimitUsd - overageUsedUsd, 0)
      : null;

  return {
    creditBalanceUsd,
    overageUsedUsd,
    overageLimitUsd,
    overageRemainingUsd,
    overagesEnabled,
    delinquency,
    subscription,
    upcomingInvoice,
  };
}
