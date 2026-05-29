import Image from "next/image";
import Link from "next/link";
import { redirect } from "next/navigation";
import { withAuth } from "@workos-inc/authkit-nextjs";
import { AppSidebar } from "@/components/app-sidebar";
import { ensureUser } from "@/lib/user";
import { ensureStripeCustomerAndSubscription } from "@/lib/stripe-provisioning";

export default async function DashboardLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const { user } = await withAuth({ ensureSignedIn: true });

  const dbUser = await ensureUser({
    id: user.id,
    email: user.email,
    firstName: user.firstName,
    lastName: user.lastName,
    profilePictureUrl: user.profilePictureUrl,
    locale: user.locale,
  });

  if (!dbUser.onboardingCompletedAt) {
    redirect("/onboarding");
  }

  await ensureStripeCustomerAndSubscription({
    id: dbUser.id,
    workosId: dbUser.workosId,
    email: dbUser.email,
    stripeCustomerId: dbUser.stripeCustomerId,
    subscriptionId: dbUser.subscriptionId,
  });

  return (
    <div className="min-h-full flex flex-col">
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
            firstName={dbUser.firstName ?? user.firstName ?? ""}
            lastName={dbUser.lastName ?? user.lastName ?? ""}
            email={dbUser.email}
            profilePictureUrl={
              dbUser.profilePictureUrl ?? user.profilePictureUrl ?? undefined
            }
          />
          <div className="min-w-0">
            {children}
          </div>
        </div>
      </div>
    </div>
  );
}
