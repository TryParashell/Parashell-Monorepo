import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";
import { verifyInternalSecret } from "@/lib/internal-auth";
import { getCreditBalance } from "@/lib/credits";
import { reportUsage } from "@/lib/billing-meter";
import { authorizeUsage } from "@/lib/billing-authorize";
import { getOverageMarkup } from "@/lib/pricing-markup";
import { reserveAndBill, releaseReservation } from "@/lib/usage-reservation";
import { debitLedgerUsage } from "@/lib/ledger-usage";
import { isLedgerEnabled, microsToUsd } from "@/lib/ledger";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

type UsageBody = {
  userId?: unknown;
  amountUsd?: unknown;
  idempotencyKey?: unknown;
};

export async function POST(request: NextRequest) {
  if (!verifyInternalSecret(request)) {
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  }

  let body: UsageBody;
  try {
    body = (await request.json()) as UsageBody;
  } catch {
    return NextResponse.json({ error: "Invalid JSON body" }, { status: 400 });
  }

  const userId = body.userId;
  const amountUsd = body.amountUsd;
  const idempotencyKey = body.idempotencyKey;

  if (typeof userId !== "string" || userId.length === 0) {
    return NextResponse.json({ error: "userId is required" }, { status: 400 });
  }
  if (typeof amountUsd !== "number" || !Number.isFinite(amountUsd)) {
    return NextResponse.json(
      { error: "amountUsd must be a finite number" },
      { status: 400 },
    );
  }
  if (typeof idempotencyKey !== "string" || idempotencyKey.length === 0) {
    return NextResponse.json(
      { error: "idempotencyKey is required" },
      { status: 400 },
    );
  }

  const decision = await authorizeUsage(userId);
  const stripeCustomerId = decision.stripeCustomerId;

  if (!stripeCustomerId) {
    return NextResponse.json(
      { reported: false, balanceUsd: 0, reason: "no_account" },
      { headers: { "Cache-Control": "no-store" } },
    );
  }

  // Ledger path: debit our own append-only ledger atomically (the authoritative
  // balance), then meter only the beyond-allotment overage to Stripe. In-plan
  // usage never touches Stripe.
  if (isLedgerEnabled()) {
    const debit = await debitLedgerUsage({
      stripeCustomerId,
      rawUsd: amountUsd,
      creditMarkup: decision.creditMarkup,
      overageMarkup: getOverageMarkup(),
      overagesEnabled: decision.overagesEnabled,
      idempotencyKey,
      cycleId: decision.cycleId,
    });

    const overageUsd = microsToUsd(debit.overageMicros);
    let reported = false;
    let units = 0;
    // Only meter to Stripe when this call actually applied the debit. On an
    // idempotent replay (`applied === false`) the overage was already metered
    // by the original call; re-metering would send a second meter event for
    // the same usage. Stripe's `identifier` dedup is only a rolling ~24h
    // window, so a duplicate arriving later would double-charge the customer —
    // the ledger's `applied` flag is the durable idempotency guarantee here.
    // (If the original call debited the overage but failed to meter, the
    // ledger-vs-Stripe reconciliation job surfaces that drift for repair.)
    if (debit.applied && overageUsd > 0) {
      try {
        const result = await reportUsage({
          stripeCustomerId,
          amountUsd: overageUsd,
          idempotencyKey,
        });
        reported = result.reported;
        units = result.units;
      } catch (err) {
        console.error(
          `[internal-billing] overage meter report failed for ${userId}:`,
          err instanceof Error ? err.message : err,
        );
        return NextResponse.json(
          { error: "Failed to report usage" },
          { status: 500 },
        );
      }
    }

    return NextResponse.json(
      {
        reported,
        units,
        applied: debit.applied,
        rawUsd: amountUsd,
        billedUsd: microsToUsd(debit.creditDebitMicros + debit.overageMicros),
        creditUsd: microsToUsd(debit.creditDebitMicros),
        overageUsd,
        overagesEnabled: decision.overagesEnabled,
        balanceUsd: microsToUsd(debit.balanceAfterMicros),
      },
      { headers: { "Cache-Control": "no-store" } },
    );
  }

  const billedUsd = await reserveAndBill({
    stripeCustomerId,
    rawUsd: amountUsd,
    balanceUsd: decision.balanceUsd,
    creditMarkup: decision.creditMarkup,
    overageMarkup: getOverageMarkup(),
    overagesEnabled: decision.overagesEnabled,
    idempotencyKey,
  });

  try {
    const result = await reportUsage({
      stripeCustomerId,
      amountUsd: billedUsd,
      idempotencyKey,
    });
    const balanceUsd = await getCreditBalance(stripeCustomerId);
    return NextResponse.json(
      {
        reported: result.reported,
        units: result.units,
        rawUsd: amountUsd,
        billedUsd,
        overagesEnabled: decision.overagesEnabled,
        balanceUsd,
      },
      { headers: { "Cache-Control": "no-store" } },
    );
  } catch (err) {
    console.error(
      `[internal-billing] usage report failed for ${userId}:`,
      err instanceof Error ? err.message : err,
    );
    await releaseReservation({ stripeCustomerId, idempotencyKey });
    return NextResponse.json(
      { error: "Failed to report usage" },
      { status: 500 },
    );
  }
}
