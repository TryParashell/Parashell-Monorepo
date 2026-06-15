import type { NextRequest } from "next/server";
import {
  extractBearerToken,
  verifyWorkosAccessToken,
} from "@/lib/access-token";
import { getUserByWorkosId } from "@/lib/user";
import { getSubscriptionState } from "@/lib/subscription";
import { getCreditBalance } from "@/lib/credits";
import { getPlanBySlug } from "@/lib/plans";

function jsonError(error: string, description: string, status: number) {
  return Response.json(
    { error, error_description: description },
    {
      status,
      headers: {
        "Cache-Control": "no-store",
        "WWW-Authenticate": 'Bearer realm="parashell", error="' + error + '"',
      },
    }
  );
}

export async function GET(request: NextRequest) {
  const token = extractBearerToken(request.headers.get("authorization"));

  if (!token) {
    return jsonError(
      "invalid_request",
      "An Authorization header with a Bearer token is required",
      401
    );
  }

  const claims = await verifyWorkosAccessToken(token);

  if (!claims || typeof claims.sub !== "string") {
    return jsonError(
      "invalid_token",
      "The access token is invalid or has expired",
      401
    );
  }

  const dbUser = await getUserByWorkosId(claims.sub);

  if (!dbUser) {
    return jsonError("invalid_token", "User account not found", 401);
  }

  const subscription = await getSubscriptionState(dbUser.stripeCustomerId);
  const plan = getPlanBySlug(subscription.planSlug);

  let creditsRemaining = 0;
  if (dbUser.stripeCustomerId) {
    try {
      creditsRemaining = await getCreditBalance(dbUser.stripeCustomerId);
    } catch (err) {
      console.error(
        "[account] Failed to resolve credit balance:",
        err instanceof Error ? err.message : err
      );
      creditsRemaining = 0;
    }
  }

  const fullName =
    [dbUser.firstName, dbUser.lastName].filter(Boolean).join(" ").trim() ||
    null;

  return Response.json(
    {
      user: {
        id: dbUser.workosId,
        email: dbUser.email,
        firstName: dbUser.firstName,
        lastName: dbUser.lastName,
        fullName,
        profilePictureUrl: dbUser.profilePictureUrl,
      },
      plan: {
        slug: subscription.planSlug,
        name: plan?.name ?? "Hobby",
        includedCredits: plan?.includedCredits ?? 0,
        status: subscription.status,
        isActive: subscription.isActive,
        currentPeriodEnd: subscription.currentPeriodEnd
          ? subscription.currentPeriodEnd.toISOString()
          : null,
        cancelAtPeriodEnd: subscription.cancelAtPeriodEnd,
      },
      credits: {
        remaining: creditsRemaining,
        currency: "usd",
      },
    },
    {
      headers: {
        "Cache-Control": "no-store",
      },
    }
  );
}
