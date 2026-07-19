import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";
import { verifyInternalSecret } from "@/lib/internal-auth";
import { reconcileCustomerOverage } from "@/lib/reconciliation";
import { getSubscriptionState } from "@/lib/subscription";
import { planAllowsOverages } from "@/lib/plans";
import { ensureOverageItem } from "@/lib/overage-item";
import { getUserByStripeCustomerId } from "@/lib/user";
import { microsToUsd } from "@/lib/ledger";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

type ReconcileBody = {
  stripeCustomerId?: unknown;
  startTime?: unknown;
  endTime?: unknown;
  cycleId?: unknown;
};

const THIRTY_FIVE_DAYS_SECONDS = 35 * 24 * 60 * 60;

export async function POST(request: NextRequest) {
  if (!verifyInternalSecret(request)) {
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  }

  let body: ReconcileBody;
  try {
    body = (await request.json()) as ReconcileBody;
  } catch {
    return NextResponse.json({ error: "Invalid JSON body" }, { status: 400 });
  }

  const stripeCustomerId = body.stripeCustomerId;
  if (typeof stripeCustomerId !== "string" || stripeCustomerId.length === 0) {
    return NextResponse.json(
      { error: "stripeCustomerId is required" },
      { status: 400 },
    );
  }

  const now = Math.floor(Date.now() / 1000);
  const endTime =
    typeof body.endTime === "number" && Number.isFinite(body.endTime)
      ? Math.floor(body.endTime)
      : now;
  const startTime =
    typeof body.startTime === "number" && Number.isFinite(body.startTime)
      ? Math.floor(body.startTime)
      : endTime - THIRTY_FIVE_DAYS_SECONDS;
  const cycleId =
    typeof body.cycleId === "string" && body.cycleId.length > 0
      ? body.cycleId
      : null;

  try {
    const subscription = await getSubscriptionState(stripeCustomerId);
    if (
      subscription.isActive &&
      subscription.subscriptionId &&
      planAllowsOverages(subscription.planSlug)
    ) {
      const dbUser = await getUserByStripeCustomerId(stripeCustomerId);
      const configuredLimitUsd =
        dbUser?.monthlyOverageLimitMicros != null
          ? microsToUsd(dbUser.monthlyOverageLimitMicros)
          : null;
      const overageReady = await ensureOverageItem(
        subscription.subscriptionId,
        subscription.planSlug,
        configuredLimitUsd,
      );
      if (!overageReady) {
        throw new Error("Overage billing is not configured");
      }
    }

    const result = await reconcileCustomerOverage({
      stripeCustomerId,
      startTime,
      endTime,
      cycleId,
    });
    if (!result.withinTolerance) {
      console.error(
        `[reconciliation] DRIFT for ${stripeCustomerId}: ledger=${result.ledgerOverageUsd} stripe=${result.stripeMeteredUsd} diff=${result.differenceUsd} tolerance=${result.toleranceUsd}`,
      );
    }
    return NextResponse.json(result, {
      headers: { "Cache-Control": "no-store" },
    });
  } catch (err) {
    console.error(
      `[reconciliation] failed for ${stripeCustomerId}:`,
      err instanceof Error ? err.message : err,
    );
    return NextResponse.json({ error: "Failed to reconcile" }, { status: 500 });
  }
}
