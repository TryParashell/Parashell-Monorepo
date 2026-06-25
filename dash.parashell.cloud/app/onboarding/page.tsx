import { redirect } from "next/navigation";
import { withAuth } from "@workos-inc/authkit-nextjs";
import { ensureUser } from "@/lib/user";
import { listCountries } from "@/lib/countries";
import { PLANS } from "@/lib/plans";
import { resolveOnboardingResume } from "@/lib/onboarding-resume";
import { OnboardingFlow } from "./onboarding-flow";

export default async function OnboardingPage() {
  const { user } = await withAuth({ ensureSignedIn: true });

  const appUser = await ensureUser(user.id);

  if (appUser.onboardingCompletedAt) {
    redirect("/dashboard");
  }

  const resume = resolveOnboardingResume({
    firstName: user.firstName,
    lastName: user.lastName,
    country: appUser.country,
  });

  return (
    <div className="flex min-h-screen items-center justify-center p-4">
      <OnboardingFlow
        email={user.email}
        initialFirstName={user.firstName ?? ""}
        initialLastName={user.lastName ?? ""}
        initialCountry={appUser.country ?? ""}
        countries={listCountries()}
        plans={PLANS}
        resume={resume}
      />
    </div>
  );
}
