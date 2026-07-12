import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";
import { verifyInternalSecret } from "@/lib/internal-auth";
import { reportUsage } from "@/lib/billing-meter";
import { authorizeUsage } from "@/lib/billing-authorize";
import { getOverageMarkup } from "@/lib/pricing-markup";
import { debitLedgerUsage } from "@/lib/ledger-usage";
import { microsToUsd, usdToMicros, markOverageMetered } from "@/lib/ledger";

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

  const debit = await debitLedgerUsage({
    stripeCustomerId,
    rawUsd: amountUsd,
    creditMarkup: decision.creditMarkup,
    overageMarkup: getOverageMarkup(),
    overagesEnabled: decision.overagesEnabled,
    overageLimitMicros:
      decision.overageLimitUsd != null
        ? usdToMicros(decision.overageLimitUsd)
        : null,
    idempotencyKey,
    cycleId: decision.cycleId,
  });

  const overageUsd = microsToUsd(debit.overageMicros);
  let reported = false;
  let units = 0;
  // Meter to Stripe whenever there is unmetered overage — including idempotent
  // replays (`applied === false`) whose earlier meter attempt failed and left
  // the ledger entry recorded but unflagged. Gating on `applied` alone would
  // silently drop that billable overage. `overageAlreadyMetered` guards against
  // re-metering an overage that was already invoiced.
  if (overageUsd > 0 && !debit.overageAlreadyMetered) {
    try {
      const result = await reportUsage({
        stripeCustomerId,
        amountUsd: overageUsd,
        idempotencyKey,
      });
      reported = result.reported;
      units = result.units;
      // Flag the ledger entry only after Stripe accepts the meter event so a
      // later replay knows not to meter it again.
      await markOverageMetered({ stripeCustomerId, idempotencyKey });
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
  } else if (overageUsd > 0 && debit.overageAlreadyMetered) {
    // Overage already metered on a prior attempt; report it as such without
    // sending a duplicate meter event.
    reported = true;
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
      overageBlockedUsd: microsToUsd(debit.overageBlockedMicros),
      overagesEnabled: decision.overagesEnabled,
      overageLimitUsd: decision.overageLimitUsd,
      balanceUsd: microsToUsd(debit.balanceAfterMicros),
    },
    { headers: { "Cache-Control": "no-store" } },
  );
}
