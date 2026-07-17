import { authkitProxy } from "@workos-inc/authkit-nextjs";
import type { NextFetchEvent, NextRequest } from "next/server";
import { handleUsageQuery } from "@/lib/usage";
import { resolveRedirectUri } from "@/lib/redirect-uri";

const redirectUri = resolveRedirectUri(
  process.env.NEXT_PUBLIC_WORKOS_REDIRECT_URI,
  process.env.APP_URL,
);

const authProxy = authkitProxy({
  redirectUri,
  middlewareAuth: {
    enabled: true,
    unauthenticatedPaths: [
      "/api/account",
      "/api/mecontrol",
      "/api/stripe/webhook",
      "/api/usage",
      "/api/internal/billing/authorize",
      "/api/internal/billing/usage",
    ],
  },
});

export default async function proxy(
  request: NextRequest,
  event: NextFetchEvent,
) {
  if (request.method === "QUERY" && request.nextUrl.pathname === "/api/usage") {
    return handleUsageQuery(request);
  }

  return authProxy(request, event);
}

export const config = {
  matcher: ["/((?!_next/static|_next/image|favicon.ico).*)"],
};
