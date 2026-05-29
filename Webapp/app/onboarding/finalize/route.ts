import { NextResponse } from "next/server";
import { withAuth } from "@workos-inc/authkit-nextjs";
import { getUserByWorkosId, completeOnboarding } from "@/lib/user";
import { getSubscriptionState } from "@/lib/subscription";

export async function GET() {
  const { user } = await withAuth({ ensureSignedIn: true });

  const appUrl = process.env.APP_URL;
  if (!appUrl) {
    return NextResponse.json(
      { error: "APP_URL is not configured" },
      { status: 500 }
    );
  }

  const dbUser = await getUserByWorkosId(user.id);
  if (!dbUser) {
    return NextResponse.redirect(`${appUrl}/onboarding`);
  }

  if (dbUser.onboardingCompletedAt) {
    return NextResponse.redirect(`${appUrl}/dashboard`);
  }

  if (
    !dbUser.firstName ||
    !dbUser.lastName ||
    !dbUser.country ||
    !dbUser.phoneVerifiedAt ||
    !dbUser.phoneHash
  ) {
    return NextResponse.redirect(`${appUrl}/onboarding`);
  }

  const subscription = await getSubscriptionState(dbUser.stripeCustomerId);
  if (!subscription.isActive) {
    return NextResponse.redirect(`${appUrl}/onboarding?error=payment_required`);
  }

  await completeOnboarding(user.id);
  return NextResponse.redirect(`${appUrl}/dashboard`);
}
