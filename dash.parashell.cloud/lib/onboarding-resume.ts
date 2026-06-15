import {
  getPhoneVerification,
  getOpenSupportTicket,
} from "@/lib/user";
import type { User } from "@/lib/schema";
import { maskE164 } from "@/lib/phone";
import {
  MAX_PHONE_SENDS,
  PHONE_RESEND_COOLDOWN_MS,
  PHONE_SUPPORT_CATEGORY,
  type ResumeState,
} from "@/lib/onboarding";

export async function resolveOnboardingResume(
  dbUser: User
): Promise<ResumeState> {
  const profileComplete = Boolean(
    dbUser.firstName && dbUser.lastName && dbUser.country
  );
  const phoneVerified = Boolean(dbUser.phoneVerifiedAt && dbUser.phoneHash);

  if (phoneVerified) {
    return { step: "plan" };
  }

  if (!profileComplete) {
    return { step: "profile" };
  }

  const verification = await getPhoneVerification(dbUser.workosId);

  if (!verification || verification.sendsCount <= 0) {
    return { step: "phone" };
  }

  if (verification.lockedAt) {
    const ticket = await getOpenSupportTicket(
      dbUser.workosId,
      PHONE_SUPPORT_CATEGORY
    );
    return {
      step: "locked",
      supportReference: ticket?.reference ?? "PS-SUPPORT",
    };
  }

  const sendsRemaining = Math.max(
    MAX_PHONE_SENDS - verification.sendsCount,
    0
  );
  const cooldownUntil = verification.lastSentAt
    ? verification.lastSentAt.getTime() + PHONE_RESEND_COOLDOWN_MS
    : null;
  const codeActive = Boolean(
    verification.codeHash &&
      verification.expiresAt &&
      verification.expiresAt.getTime() > Date.now()
  );

  if (!codeActive && sendsRemaining <= 0) {
    return { step: "phone" };
  }

  return {
    step: "verify",
    maskedNumber: maskE164(verification.phoneE164),
    sendsRemaining,
    cooldownUntil,
  };
}
