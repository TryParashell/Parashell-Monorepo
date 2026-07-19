import { enforceUserRateLimit } from "@/lib/rate-limit";
import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";
import { withAuth } from "@workos-inc/authkit-nextjs";
import {
  getUserByWorkosId,
  setOveragesEnabled,
  setMonthlyOverageLimitMicros,
} from "@/lib/user";
import { getSubscriptionState } from "@/lib/subscription";
import { planAllowsOverages } from "@/lib/plans";
import { ensureOverageItem } from "@/lib/overage-item";
import { usdToMicros, microsToUsd } from "@/lib/ledger";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export async function POST(request: NextRequest) {
  const { user } = await withAuth({ ensureSignedIn: true });
  const rateLimitResponse = await enforceUserRateLimit(user.id);
  if (rateLimitResponse) return rateLimitResponse;

  let body: unknown;
  try {
    body = await request.json();
  } catch {
    return NextResponse.json({ error: "Invalid JSON body" }, { status: 400 });
  }

  if (
    typeof body !== "object" ||
    body === null ||
    typeof (body as { enabled?: unknown }).enabled !== "boolean"
  ) {
    return NextResponse.json(
      { error: "enabled must be a boolean" },
      { status: 400 },
    );
  }
  const enabled = (body as { enabled: boolean }).enabled;

  const rawLimit = (body as { monthlyLimitUsd?: unknown }).monthlyLimitUsd;
  let limitProvided = false;
  let limitMicros: bigint | null = null;
  if (rawLimit !== undefined) {
    limitProvided = true;
    if (rawLimit === null) {
      limitMicros = null;
    } else if (
      typeof rawLimit === "number" &&
      Number.isFinite(rawLimit) &&
      rawLimit >= 0
    ) {
      limitMicros = usdToMicros(rawLimit);
    } else {
      return NextResponse.json(
        { error: "monthlyLimitUsd must be null or a non-negative number" },
        { status: 400 },
      );
    }
  }

  const dbUser = await getUserByWorkosId(user.id);
  if (!dbUser) {
    return NextResponse.json({ error: "User not found" }, { status: 404 });
  }

  const subscription = await getSubscriptionState(dbUser.stripeCustomerId);

  if (enabled) {
    if (!subscription.isActive || !planAllowsOverages(subscription.planSlug)) {
      return NextResponse.json(
        { error: "Overages are only available on active paid plans" },
        { status: 400 },
      );
    }

    if (!subscription.subscriptionId) {
      return NextResponse.json(
        { error: "No active subscription to attach overage billing to" },
        { status: 400 },
      );
    }

    const effectiveLimitMicros = limitProvided
      ? limitMicros
      : (dbUser.monthlyOverageLimitMicros ?? null);
    const configuredLimitUsd =
      effectiveLimitMicros !== null ? microsToUsd(effectiveLimitMicros) : null;

    let ensured = false;
    try {
      ensured = await ensureOverageItem(
        subscription.subscriptionId,
        subscription.planSlug,
        configuredLimitUsd,
      );
    } catch (err) {
      console.error(
        `[settings-overages] Failed to ensure overage item for ${user.id}:`,
        err instanceof Error ? err.message : err,
      );
      return NextResponse.json(
        { error: "Failed to enable overages" },
        { status: 500 },
      );
    }

    if (!ensured) {
      return NextResponse.json(
        { error: "Overage billing is not configured" },
        { status: 500 },
      );
    }
  }

  const updated = await setOveragesEnabled(user.id, enabled);
  if (!updated) {
    return NextResponse.json(
      { error: "Failed to update overages preference" },
      { status: 500 },
    );
  }

  let limitResult = updated.monthlyOverageLimitMicros ?? null;
  if (limitProvided) {
    const limited = await setMonthlyOverageLimitMicros(user.id, limitMicros);
    if (!limited) {
      return NextResponse.json(
        { error: "Failed to update spend limit" },
        { status: 500 },
      );
    }
    limitResult = limited.monthlyOverageLimitMicros ?? null;
  }

  return NextResponse.json(
    {
      overagesEnabled: updated.overagesEnabled,
      monthlyLimitUsd:
        limitResult !== null ? Number(limitResult) / 1_000_000 : null,
    },
    { headers: { "Cache-Control": "no-store" } },
  );
}
