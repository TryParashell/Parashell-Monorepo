export type OnboardingStep = "profile" | "plan";

export type ResumeState = { step: "profile" } | { step: "plan" };

export function isProfileComplete(params: {
  firstName: string | null | undefined;
  lastName: string | null | undefined;
  country: string | null | undefined;
}): boolean {
  return Boolean(params.firstName && params.lastName && params.country);
}
