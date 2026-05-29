import { redirect } from "next/navigation";
import { withAuth } from "@workos-inc/authkit-nextjs";
import { ensureUser } from "@/lib/user";
import { countryCodeFromLocale } from "@/lib/countries";
import { PLANS } from "@/lib/plans";
import { OnboardingFlow } from "./onboarding-flow";

export default async function OnboardingPage() {
  const { user } = await withAuth({ ensureSignedIn: true });

  const dbUser = await ensureUser({
    id: user.id,
    email: user.email,
    firstName: user.firstName,
    lastName: user.lastName,
    profilePictureUrl: user.profilePictureUrl,
    locale: user.locale,
  });

  if (dbUser.onboardingCompletedAt) {
    redirect("/dashboard");
  }

  const initialCountry =
    dbUser.country ?? countryCodeFromLocale(user.locale) ?? "";

  return (
    <div className="flex min-h-screen items-center justify-center p-4">
      <OnboardingFlow
        email={dbUser.email}
        initialFirstName={dbUser.firstName ?? user.firstName ?? ""}
        initialLastName={dbUser.lastName ?? user.lastName ?? ""}
        initialCountry={initialCountry}
        plans={PLANS}
      />
    </div>
  );
}
