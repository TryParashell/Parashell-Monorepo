import Image from "next/image";
import Link from "next/link";
import { redirect } from "next/navigation";
import { withAuth } from "@workos-inc/authkit-nextjs";
import { AppSidebar } from "@/components/app-sidebar";
import { Toaster } from "@/components/ui/sonner";
import { FreePromoBlockedToast } from "@/components/free-promo-blocked-toast";
import { ensureUser } from "@/lib/user";
import { ensureStripeCustomer } from "@/lib/stripe-provisioning";
import { resolveFreePromoBlock } from "@/lib/anti-fraud";

export default async function DashboardLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const { user } = await withAuth({ ensureSignedIn: true });

  const appUser = await ensureUser(user.id);

  if (!appUser.onboardingCompletedAt) {
    redirect("/onboarding");
  }

  await ensureStripeCustomer({
    workosId: user.id,
    email: user.email,
    stripeCustomerId: appUser.stripeCustomerId,
    firstName: appUser.firstName,
    lastName: appUser.lastName,
    country: appUser.country,
  });

  const freePromoBlock = await resolveFreePromoBlock(appUser.stripeCustomerId);

  return (
    <div className="min-h-full flex flex-col">
      <Toaster />
      <FreePromoBlockedToast
        blocked={freePromoBlock.blocked}
        subscriptionId={freePromoBlock.subscriptionId}
      />
      <div className="w-full px-5 py-4">
        <Link href="/dashboard" className="inline-flex">
          <Image
            src="/logo.svg"
            alt="Home"
            width={32}
            height={32}
            className="brightness-0 dark:brightness-100"
          />
        </Link>
      </div>
      <div className="flex-1 w-full max-w-7xl mx-auto px-5 pt-4 pb-12">
        <div className="grid grid-cols-1 gap-10 md:grid-cols-[240px_minmax(0,1fr)]">
          <AppSidebar
            firstName={appUser.firstName ?? user.firstName ?? ""}
            lastName={appUser.lastName ?? user.lastName ?? ""}
            email={user.email}
            profilePictureUrl={user.profilePictureUrl ?? undefined}
          />
          <div className="min-w-0">{children}</div>
        </div>
      </div>
    </div>
  );
}
