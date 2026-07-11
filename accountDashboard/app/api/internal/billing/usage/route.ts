import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";
import { verifyInternalSecret } from "@/lib/internal-auth";
import { getUserByWorkosId } from "@/lib/user";
import { getCreditBalance } from "@/lib/credits";
import { reportUsage } from "@/lib/billing-meter";
import {
  computeBilledUsd,
  getCreditMarkup,
  getOverageMarkup,
} from "@/lib/pricing-markup";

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

  const dbUser = await getUserByWorkosId(userId);
  const stripeCustomerId = dbUser?.stripeCustomerId ?? null;

  if (!stripeCustomerId) {
    return NextResponse.json(
      { reported: false, balanceUsd: 0, reason: "no_account" },
      { headers: { "Cache-Control": "no-store" } },
    );
  }

  try {
    const balanceBefore = await getCreditBalance(stripeCustomerId);
    const billedUsd = computeBilledUsd({
      rawUsd: amountUsd,
      balanceUsd: balanceBefore,
      creditMarkup: getCreditMarkup(),
      overageMarkup: getOverageMarkup(),
    });

    const result = await reportUsage({
      stripeCustomerId,
      amountUsd: billedUsd,
      idempotencyKey,
    });
    const balanceUsd = await getCreditBalance(stripeCustomerId);
    return NextResponse.json(
      {
        reported: result.reported,
        cents: result.cents,
        rawUsd: amountUsd,
        billedUsd,
        balanceUsd,
      },
      { headers: { "Cache-Control": "no-store" } },
    );
  } catch (err) {
    console.error(
      `[internal-billing] usage report failed for ${userId}:`,
      err instanceof Error ? err.message : err,
    );
    return NextResponse.json(
      { error: "Failed to report usage" },
      { status: 500 },
    );
  }
}
