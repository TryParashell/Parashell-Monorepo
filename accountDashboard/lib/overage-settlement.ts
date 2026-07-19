import type Stripe from "stripe";
import { getStripe } from "@/lib/stripe";
import { getUserByWorkosId } from "@/lib/user";
import { getSubscriptionState, cycleIdFor } from "@/lib/subscription";
import { planAllowsOverages } from "@/lib/plans";
import { getUnsettledOverageMicros } from "@/lib/ledger";
import {
  createOpenSettlement,
  getOpenSettlement,
} from "@/lib/overage-settlements";

export const OVERAGE_SETTLEMENT_FLAG = "parashell_overage_settlement";

export type SettlementResult =
  | {
      status: "issued";
      invoiceId: string;
      amountDueUsd: number;
      hostedInvoiceUrl: string | null;
      paid: boolean;
    }
  | { status: "pending"; invoiceId: string }
  | { status: "nothing_to_settle" }
  | { status: "unavailable"; reason: string };

function isNothingToInvoiceError(err: unknown): boolean {
  if (typeof err !== "object" || err === null) {
    return false;
  }
  const message = (err as { message?: unknown }).message;
  const code = (err as { code?: unknown }).code;
  return (
    (typeof message === "string" &&
      message.toLowerCase().includes("nothing to invoice")) ||
    code === "invoice_no_subscription_line_items"
  );
}

async function discardInvoice(
  stripe: Stripe,
  invoice: Stripe.Invoice,
): Promise<void> {
  if (!invoice.id) {
    return;
  }
  try {
    if (invoice.status === "draft") {
      await stripe.invoices.del(invoice.id);
    } else {
      await stripe.invoices.voidInvoice(invoice.id);
    }
  } catch (err) {
    console.error(
      `[overage-settlement] Failed to discard empty invoice ${invoice.id}:`,
      err instanceof Error ? err.message : err,
    );
  }
}

export async function createOverageSettlement(params: {
  workosId: string;
}): Promise<SettlementResult> {
  const dbUser = await getUserByWorkosId(params.workosId);
  const stripeCustomerId = dbUser?.stripeCustomerId ?? null;

  if (!dbUser || !stripeCustomerId) {
    return { status: "unavailable", reason: "no_account" };
  }

  const openSettlement = await getOpenSettlement(stripeCustomerId);
  if (openSettlement) {
    return { status: "pending", invoiceId: openSettlement.invoiceId };
  }

  const subscription = await getSubscriptionState(stripeCustomerId);
  if (
    !subscription.isActive ||
    !subscription.subscriptionId ||
    !planAllowsOverages(subscription.planSlug)
  ) {
    return { status: "unavailable", reason: "no_active_subscription" };
  }

  const cycleId = cycleIdFor(subscription);
  const unsettledMicros = await getUnsettledOverageMicros(
    stripeCustomerId,
    cycleId,
  );
  if (unsettledMicros <= 0n) {
    return { status: "nothing_to_settle" };
  }

  const stripe = await getStripe();

  let draft: Stripe.Invoice;
  try {
    draft = await stripe.invoices.create(
      {
        customer: stripeCustomerId,
        subscription: subscription.subscriptionId,
        auto_advance: false,
        collection_method: "charge_automatically",
        metadata: {
          [OVERAGE_SETTLEMENT_FLAG]: "true",
          settle_overage_micros: unsettledMicros.toString(),
          cycle_id: cycleId ?? "",
          workos_id: params.workosId,
        },
      },
      {
        idempotencyKey: `overage_settle_${stripeCustomerId}_${cycleId ?? "none"}_${unsettledMicros.toString()}`,
      },
    );
  } catch (err) {
    if (isNothingToInvoiceError(err)) {
      return { status: "nothing_to_settle" };
    }
    throw err;
  }

  let finalized: Stripe.Invoice;
  try {
    finalized = await stripe.invoices.finalizeInvoice(draft.id as string);
  } catch (err) {
    await discardInvoice(stripe, draft);
    throw err;
  }

  if ((finalized.amount_due ?? 0) <= 0) {
    await discardInvoice(stripe, finalized);
    return { status: "nothing_to_settle" };
  }

  const invoiceId = finalized.id as string;
  await createOpenSettlement({
    invoiceId,
    stripeCustomerId,
    cycleId,
    amountMicros: unsettledMicros,
  });

  let paid = finalized.status === "paid";
  if (!paid) {
    try {
      const collected = await stripe.invoices.pay(invoiceId);
      paid = collected.status === "paid";
    } catch (err) {
      console.error(
        `[overage-settlement] Auto-charge failed for invoice ${invoiceId}; ` +
          `it remains open for the customer to pay:`,
        err instanceof Error ? err.message : err,
      );
    }
  }

  return {
    status: "issued",
    invoiceId,
    amountDueUsd: (finalized.amount_due ?? 0) / 100,
    hostedInvoiceUrl: finalized.hosted_invoice_url ?? null,
    paid,
  };
}
