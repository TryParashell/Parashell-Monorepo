import { NextResponse } from "next/server";
import { withAuth } from "@workos-inc/authkit-nextjs";
import { enforceUserRateLimit } from "@/lib/rate-limit";
import { createOverageSettlement } from "@/lib/overage-settlement";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

const UNAVAILABLE_STATUS: Record<string, number> = {
  no_account: 400,
  no_active_subscription: 400,
};

export async function POST() {
  const { user } = await withAuth({ ensureSignedIn: true });
  const rateLimitResponse = await enforceUserRateLimit(user.id);
  if (rateLimitResponse) return rateLimitResponse;

  let result: Awaited<ReturnType<typeof createOverageSettlement>>;
  try {
    result = await createOverageSettlement({ workosId: user.id });
  } catch (err) {
    console.error(
      `[settle-overage] Failed to settle overage for ${user.id}:`,
      err instanceof Error ? err.message : err,
    );
    return NextResponse.json(
      { error: "Failed to issue overage invoice" },
      { status: 500 },
    );
  }

  if (result.status === "unavailable") {
    return NextResponse.json(
      { error: "Overage settlement is not available", reason: result.reason },
      { status: UNAVAILABLE_STATUS[result.reason] ?? 400 },
    );
  }

  return NextResponse.json(result, {
    headers: { "Cache-Control": "no-store" },
  });
}
