export const MAX_PHONE_SENDS = 3;
export const PHONE_RESEND_COOLDOWN_MS = 60 * 1000;
export const PHONE_CODE_TTL_MS = 10 * 60 * 1000;
export const PHONE_MAX_VERIFY_ATTEMPTS = 5;
export const PHONE_SUPPORT_CATEGORY = "phone_verification";

export type OnboardingStep =
  | "profile"
  | "phone"
  | "verify"
  | "locked"
  | "plan";

export type ResumeState =
  | { step: "profile" }
  | { step: "phone" }
  | {
      step: "verify";
      maskedNumber: string;
      sendsRemaining: number;
      cooldownUntil: number | null;
    }
  | { step: "locked"; supportReference: string }
  | { step: "plan" };
