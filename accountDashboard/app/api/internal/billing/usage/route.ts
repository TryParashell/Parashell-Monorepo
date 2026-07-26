import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";
import { verifyInternalSecret } from "@/lib/internal-auth";
import { authorizeUsage } from "@/lib/billing-authorize";
import { debitLedgerUsage } from "@/lib/ledger-usage";
import { microsToUsd } from "@/lib/ledger";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

type UsageBody = {
  userId?: unknown;
  amountUsd?: unknown;
  idempotencyKey?: unknown;
  chatId?: unknown;
  messageId?: unknown;
};

function optionalId(value: unknown): string | null {
  return typeof value === "string" && value.length > 0 ? value : null;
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
    idempotencyKey,
    cycleId: decision.cycleId,
    chatId: optionalId(body.chatId),
    messageId: optionalId(body.messageId),
  });

  return NextResponse.json(
    {
      reported: true,
      applied: debit.applied,
      rawUsd: amountUsd,
      billedUsd: microsToUsd(debit.creditDebitMicros),
      creditUsd: microsToUsd(debit.creditDebitMicros),
      balanceUsd: microsToUsd(debit.balanceAfterMicros),
    },
    { headers: { "Cache-Control": "no-store" } },
  );
}
