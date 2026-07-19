import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";
import { verifyInternalSecret } from "@/lib/internal-auth";
import { reportUsage } from "@/lib/billing-meter";
import { authorizeUsage } from "@/lib/billing-authorize";
import { getOverageMarkup } from "@/lib/pricing-markup";
import { debitLedgerUsage } from "@/lib/ledger-usage";
import { microsToUsd, usdToMicros, markOverageMetered } from "@/lib/ledger";
import { getUserByWorkosId } from "@/lib/user";
import { maybeIssueThresholdInvoice } from "@/lib/threshold-invoice";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

type UsageBody = {
  userId?: unknown;
  amountUsd?: unknown;
  idempotencyKey?: unknown;
};

const METER_FLAG_MAX_ATTEMPTS = 3;

// Persist the `metered` flag on the overage ledger entry after Stripe has
// already accepted the meter event. A failure here must never surface as a
// request error (that would trigger a double-meter on retry), so we retry a
// bounded number of times and, on persistent failure, log critically and give
// up — the meter event is already in Stripe and reconciliation covers drift.
async function markOverageMeteredWithRetry(
  stripeCustomerId: string,
  idempotencyKey: string,
  userId: string,
): Promise<void> {
  for (let attempt = 1; attempt <= METER_FLAG_MAX_ATTEMPTS; attempt++) {
    try {
      await markOverageMetered({ stripeCustomerId, idempotencyKey });
      return;
    } catch (err) {
      if (attempt === METER_FLAG_MAX_ATTEMPTS) {
        console.error(
          `[internal-billing] CRITICAL: overage metered to Stripe but failed ` +
            `to flag ledger entry for ${userId} (${idempotencyKey}) after ` +
            `${METER_FLAG_MAX_ATTEMPTS} attempts; a later retry may re-meter. ` +
            `Reconciliation will surface any drift:`,
          err instanceof Error ? err.message : err,
        );
        return;
      }
    }
  }
}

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
    let meterResult: { reported: boolean; units: number };
    try {
      meterResult = await reportUsage({
        stripeCustomerId,
        amountUsd: overageUsd,
        idempotencyKey,
      });
    } catch (err) {
      // The meter event was never accepted by Stripe, so nothing is invoiced
      // yet. Return 500 so the backend retries with the same idempotencyKey;
      // the replay finds the overage still unflagged and re-meters it.
      console.error(
        `[internal-billing] overage meter report failed for ${userId}:`,
        err instanceof Error ? err.message : err,
      );
      return NextResponse.json(
        { error: "Failed to report usage" },
        { status: 500 },
      );
    }

    reported = meterResult.reported;
    units = meterResult.units;

    // Stripe has now accepted the meter event, so the overage is invoiced. The
    // flag write is a SEPARATE concern: if it fails we must NOT return an error,
    // because a retry would replay with overageAlreadyMetered:false and send a
    // second meter event (Stripe's `identifier` dedup is only a rolling window)
    // — double-billing an already-invoiced overage. Retry the flag write a few
    // times and, if it still fails, log critically but return success. The
    // reconciliation endpoint catches any residual drift.
    await markOverageMeteredWithRetry(stripeCustomerId, idempotencyKey, userId);
  } else if (overageUsd > 0 && debit.overageAlreadyMetered) {
    // Overage already metered on a prior attempt; report it as such without
    // sending a duplicate meter event.
    reported = true;
  }

  if (overageUsd > 0 && debit.applied && decision.overageLimitUsd != null) {
    try {
      const dbUser = await getUserByWorkosId(userId);
      await maybeIssueThresholdInvoice({
        stripeCustomerId,
        planSlug: decision.planSlug,
        userLimitMicros: dbUser?.monthlyOverageLimitMicros ?? null,
        cycleId: decision.cycleId,
      });
    } catch (err) {
      console.error(
        `[internal-billing] threshold invoice check failed for ${userId}:`,
        err instanceof Error ? err.message : err,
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
      overageBlockedUsd: microsToUsd(debit.overageBlockedMicros),
      overagesEnabled: decision.overagesEnabled,
      overageLimitUsd: decision.overageLimitUsd,
      balanceUsd: microsToUsd(debit.balanceAfterMicros),
    },
    { headers: { "Cache-Control": "no-store" } },
  );
}
