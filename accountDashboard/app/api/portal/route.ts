import { enforceUserRateLimit } from "@/lib/rate-limit";
import { NextResponse } from "next/server";
import { withAuth } from "@workos-inc/authkit-nextjs";
import { getStripe } from "@/lib/stripe";
import { getUserByWorkosId } from "@/lib/user";

export async function GET() {
  const { user } = await withAuth({ ensureSignedIn: true });
  const rateLimitResponse = await enforceUserRateLimit(user.id);
  if (rateLimitResponse) return rateLimitResponse;
  const dbUser = await getUserByWorkosId(user.id);

  if (!dbUser) {
    return NextResponse.json(
      { error: "User not found" },
      { status: 404 }
    );
  }

  if (!dbUser.stripeCustomerId) {
    return NextResponse.json(
      { error: "No billing account found. Please subscribe to a plan first." },
      { status: 400 }
    );
  }

  if (dbUser.workosId !== user.id) {
    return NextResponse.json(
      { error: "Unauthorized" },
      { status: 403 }
    );
  }

  const stripe = await getStripe();
  const appUrl = process.env.APP_URL;
  if (!appUrl) {
    return NextResponse.json(
      { error: "APP_URL is not configured" },
      { status: 500 }
    );
  }

  let session;
  try {
    session = await stripe.billingPortal.sessions.create({
      customer: dbUser.stripeCustomerId,
      return_url: `${appUrl}/dashboard/billing`,
    });
  } catch (err) {
    console.error(
      `[portal] Failed to create billing portal session for customer ${dbUser.stripeCustomerId}:`,
      err instanceof Error ? err.message : err
    );
    return NextResponse.json(
      { error: "Failed to create billing portal session" },
      { status: 500 }
    );
  }

  return NextResponse.redirect(session.url);
}
