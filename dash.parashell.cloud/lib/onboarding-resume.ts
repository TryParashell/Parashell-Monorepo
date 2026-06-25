import type { User } from "@/lib/schema";
import { type ResumeState } from "@/lib/onboarding";

export async function resolveOnboardingResume(
  dbUser: User,
): Promise<ResumeState> {
  const profileComplete = Boolean(
    dbUser.firstName && dbUser.lastName && dbUser.country,
  );

  return profileComplete ? { step: "plan" } : { step: "profile" };
}
