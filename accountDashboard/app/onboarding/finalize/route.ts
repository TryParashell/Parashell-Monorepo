import { enforceUserRateLimit } from "@/lib/rate-limit";
import { NextResponse } from "next/server";
import { withAuth } from "@workos-inc/authkit-nextjs";
import { getUserByWorkosId, completeOnboarding } from "@/lib/user";
import { isProfileComplete } from "@/lib/onboarding";
import { getSubscriptionState } from "@/lib/subscription";

export async function GET() {
  const { user } = await withAuth({ ensureSignedIn: true });
  const rateLimitResponse = await enforceUserRateLimit(user.id);
  if (rateLimitResponse) return rateLimitResponse;

  const appUrl = process.env.APP_URL;
  if (!appUrl) {
    return NextResponse.json(
      { error: "APP_URL is not configured" },
      { status: 500 },
    );
  }

  const appUser = await getUserByWorkosId(user.id);
  if (!appUser) {
    return NextResponse.redirect(`${appUrl}/onboarding`);
  }

  if (appUser.onboardingCompletedAt) {
    return NextResponse.redirect(`${appUrl}/dashboard`);
  }

  if (
    !isProfileComplete({
      firstName: appUser.firstName,
      lastName: appUser.lastName,
      country: appUser.country,
    })
  ) {
    return NextResponse.redirect(`${appUrl}/onboarding`);
  }

  const subscription = await getSubscriptionState(appUser.stripeCustomerId);
  if (!subscription.isActive) {
    return NextResponse.redirect(`${appUrl}/onboarding?error=payment_required`);
  }

  await completeOnboarding(user.id);
  return NextResponse.redirect(`${appUrl}/dashboard`);
}
