import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";
import { verifyInternalSecret } from "@/lib/internal-auth";
import { authorizeUsage } from "@/lib/billing-authorize";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export async function POST(request: NextRequest) {
  if (!verifyInternalSecret(request)) {
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  }

  let body: unknown;
  try {
    body = await request.json();
  } catch {
    return NextResponse.json({ error: "Invalid JSON body" }, { status: 400 });
  }

  const userId =
    body && typeof body === "object" && "userId" in body
      ? (body as { userId?: unknown }).userId
      : undefined;

  if (typeof userId !== "string" || userId.length === 0) {
    return NextResponse.json({ error: "userId is required" }, { status: 400 });
  }

  try {
    const decision = await authorizeUsage(userId);
    return NextResponse.json(decision, {
      headers: { "Cache-Control": "no-store" },
    });
  } catch (err) {
    console.error(
      `[internal-billing] authorize failed for ${userId}:`,
      err instanceof Error ? err.message : err,
    );
    return NextResponse.json(
      { error: "Failed to authorize usage" },
      { status: 500 },
    );
  }
}
