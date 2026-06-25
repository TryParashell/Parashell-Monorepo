import { isProfileComplete, type ResumeState } from "@/lib/onboarding";

export function resolveOnboardingResume(params: {
  firstName: string | null | undefined;
  lastName: string | null | undefined;
  country: string | null | undefined;
}): ResumeState {
  return isProfileComplete(params) ? { step: "plan" } : { step: "profile" };
}
