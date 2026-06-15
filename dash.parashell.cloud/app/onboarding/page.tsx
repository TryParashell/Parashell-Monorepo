import { redirect } from "next/navigation";
import { withAuth } from "@workos-inc/authkit-nextjs";
import { ensureUser } from "@/lib/user";
import { listCountries } from "@/lib/countries";
import { PLANS } from "@/lib/plans";
import { resolveOnboardingResume } from "@/lib/onboarding-resume";
import { OnboardingFlow } from "./onboarding-flow";

export default async function OnboardingPage() {
  const { user } = await withAuth({ ensureSignedIn: true });

  const dbUser = await ensureUser({
    id: user.id,
    email: user.email,
    firstName: user.firstName,
    lastName: user.lastName,
    profilePictureUrl: user.profilePictureUrl,
  });

  if (dbUser.onboardingCompletedAt) {
    redirect("/dashboard");
  }

  const resume = await resolveOnboardingResume(dbUser);

  return (
    <div className="flex min-h-screen items-center justify-center p-4">
      <OnboardingFlow
        email={dbUser.email}
        initialFirstName={dbUser.firstName ?? user.firstName ?? ""}
        initialLastName={dbUser.lastName ?? user.lastName ?? ""}
        initialCountry={dbUser.country ?? ""}
        countries={listCountries()}
        plans={PLANS}
        resume={resume}
      />
    </div>
  );
}
