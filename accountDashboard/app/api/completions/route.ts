import { enforceUserRateLimit } from "@/lib/rate-limit";
import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";
import { withAuth } from "@workos-inc/authkit-nextjs";
import {
  getChatsPage,
  getCompletionsPage,
  normalizePage,
  normalizePageSize,
  normalizeView,
} from "@/lib/completions";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export async function GET(request: NextRequest) {
  const { user } = await withAuth({ ensureSignedIn: true });
  const rateLimitResponse = await enforceUserRateLimit(user.id);
  if (rateLimitResponse) return rateLimitResponse;

  const url = new URL(request.url);
  const view = normalizeView(url.searchParams.get("view"));
  const page = normalizePage(url.searchParams.get("page"));
  const pageSize = normalizePageSize(url.searchParams.get("pageSize"));

  try {
    const payload =
      view === "chats"
        ? await getChatsPage(user.id, page, pageSize)
        : await getCompletionsPage(user.id, page, pageSize);

    return NextResponse.json(payload, {
      headers: { "Cache-Control": "no-store" },
    });
  } catch (err) {
    console.error(
      "[completions] Failed to load completions:",
      err instanceof Error ? err.message : err,
    );
    return NextResponse.json(
      { error: "Failed to load completions" },
      { status: 500, headers: { "Cache-Control": "no-store" } },
    );
  }
}
