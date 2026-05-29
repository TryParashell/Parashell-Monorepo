"use server";

import { createHash, randomInt, timingSafeEqual } from "node:crypto";
import { redirect } from "next/navigation";
import { z } from "zod";
import { withAuth, getWorkOS } from "@workos-inc/authkit-nextjs";
import {
  saveOnboardingProfile,
  completeOnboarding,
  getUserByWorkosId,
  isPhoneHashTaken,
  setUserPhoneVerified,
  recordPhoneCodeSent,
  getPhoneVerification,
  incrementPhoneVerificationAttempts,
  clearPhoneVerificationCode,
  lockPhoneVerification,
  logSupportTicket,
} from "@/lib/user";
import { isValidCountryCode } from "@/lib/countries";
import { parsePhone } from "@/lib/phone";
import { sendVerificationSms } from "@/lib/sms";
import { verifyHcaptchaToken } from "@/lib/hcaptcha";
import { getPlanBySlug } from "@/lib/plans";

const CODE_TTL_MS = 10 * 60 * 1000;
const MAX_VERIFY_ATTEMPTS = 5;
const MAX_SENDS = 3;
const RESEND_COOLDOWN_MS = 60 * 1000;
const SUPPORT_CATEGORY = "phone_verification";

function hashCode(code: string): string {
  return createHash("sha256").update(code).digest("hex");
}

function generateCode(): string {
  return randomInt(0, 1_000_000).toString().padStart(6, "0");
}

function codesMatch(input: string, storedHash: string): boolean {
  const inputHash = hashCode(input);
  const a = Buffer.from(inputHash, "hex");
  const b = Buffer.from(storedHash, "hex");
  if (a.length !== b.length) {
    return false;
  }
  return timingSafeEqual(a, b);
}

function maskE164(e164: string): string {
  if (e164.length <= 4) {
    return e164;
  }
  const visible = e164.slice(-2);
  const prefix = e164.slice(0, 3);
  return `${prefix}${"\u2022".repeat(Math.max(e164.length - 5, 3))}${visible}`;
}

async function lockAndOpenTicket(
  workosId: string,
  maskedNumber: string
): Promise<string> {
  await lockPhoneVerification(workosId);
  const ticket = await logSupportTicket({
    workosId,
    category: SUPPORT_CATEGORY,
    details: `Phone verification lockout after ${MAX_SENDS} codes for ${maskedNumber}.`,
  });
  return ticket?.reference ?? "PS-SUPPORT";
}

const profileSchema = z.object({
  firstName: z
    .string()
    .trim()
    .min(1, "First name is required")
    .max(255, "First name is too long"),
  lastName: z
    .string()
    .trim()
    .min(1, "Last name is required")
    .max(255, "Last name is too long"),
  country: z
    .string()
    .trim()
    .toUpperCase()
    .refine((value) => isValidCountryCode(value), "Select a valid country"),
});

export type ProfileFormState = {
  ok: boolean;
  errors: {
    firstName?: string;
    lastName?: string;
    country?: string;
    captcha?: string;
    form?: string;
  };
};

export async function submitOnboardingProfile(
  _prevState: ProfileFormState,
  formData: FormData
): Promise<ProfileFormState> {
  const { user } = await withAuth({ ensureSignedIn: true });

  const parsed = profileSchema.safeParse({
    firstName: formData.get("firstName"),
    lastName: formData.get("lastName"),
    country: formData.get("country"),
  });

  if (!parsed.success) {
    const fieldErrors = parsed.error.flatten().fieldErrors;
    return {
      ok: false,
      errors: {
        firstName: fieldErrors.firstName?.[0],
        lastName: fieldErrors.lastName?.[0],
        country: fieldErrors.country?.[0],
      },
    };
  }

  const captchaToken = formData.get("hcaptchaToken");
  if (typeof captchaToken !== "string" || captchaToken.length === 0) {
    return {
      ok: false,
      errors: {
        captcha: "Please complete the captcha to continue.",
      },
    };
  }

  const captchaOk = await verifyHcaptchaToken(captchaToken);
  if (!captchaOk) {
    return {
      ok: false,
      errors: {
        captcha: "Captcha verification failed. Please try again.",
      },
    };
  }

  const { firstName, lastName, country } = parsed.data;

  try {
    await getWorkOS().userManagement.updateUser({
      userId: user.id,
      firstName,
      lastName,
    });
  } catch (err) {
    console.error(
      `[onboarding] Failed to sync profile to WorkOS for user ${user.id}:`,
      err instanceof Error ? err.message : err
    );
    return {
      ok: false,
      errors: {
        form: "We couldn't save your details. Please try again.",
      },
    };
  }

  const saved = await saveOnboardingProfile({
    workosId: user.id,
    firstName,
    lastName,
    country,
  });

  if (!saved) {
    return {
      ok: false,
      errors: {
        form: "We couldn't save your details. Please try again.",
      },
    };
  }

  return { ok: true, errors: {} };
}

const phoneSchema = z.object({
  region: z
    .string()
    .trim()
    .toUpperCase()
    .refine((value) => isValidCountryCode(value), "Select a valid country"),
  phone: z.string().trim().min(1, "Phone number is required").max(40),
});

export type PhoneSendState = {
  status: "idle" | "sent" | "locked";
  maskedNumber: string | null;
  sendsRemaining: number;
  cooldownUntil: number | null;
  supportReference: string | null;
  error: string | null;
};

export async function sendPhoneCode(
  _prevState: PhoneSendState,
  formData: FormData
): Promise<PhoneSendState> {
  const { user } = await withAuth({ ensureSignedIn: true });

  const dbUser = await getUserByWorkosId(user.id);
  if (!dbUser) {
    return {
      status: "idle",
      maskedNumber: null,
      sendsRemaining: MAX_SENDS,
      cooldownUntil: null,
      supportReference: null,
      error: "Account not found. Please sign in again.",
    };
  }

  if (!dbUser.firstName || !dbUser.lastName || !dbUser.country) {
    return {
      status: "idle",
      maskedNumber: null,
      sendsRemaining: MAX_SENDS,
      cooldownUntil: null,
      supportReference: null,
      error: "Complete your profile before verifying your phone.",
    };
  }

  const existing = await getPhoneVerification(user.id);

  if (existing?.lockedAt) {
    const reference = await lockAndOpenTicket(
      user.id,
      maskE164(existing.phoneE164)
    );
    return {
      status: "locked",
      maskedNumber: maskE164(existing.phoneE164),
      sendsRemaining: 0,
      cooldownUntil: null,
      supportReference: reference,
      error: null,
    };
  }

  const rawPhone = formData.get("phone");
  const hasNewNumber = typeof rawPhone === "string" && rawPhone.trim().length > 0;

  let phoneE164: string;
  let phoneHash: string;

  if (hasNewNumber) {
    const parsed = phoneSchema.safeParse({
      region: formData.get("region"),
      phone: rawPhone,
    });

    if (!parsed.success) {
      const fieldErrors = parsed.error.flatten().fieldErrors;
      return {
        status: existing ? "sent" : "idle",
        maskedNumber: existing ? maskE164(existing.phoneE164) : null,
        sendsRemaining: Math.max(MAX_SENDS - (existing?.sendsCount ?? 0), 0),
        cooldownUntil: null,
        supportReference: null,
        error:
          fieldErrors.phone?.[0] ??
          fieldErrors.region?.[0] ??
          "Enter a valid phone number.",
      };
    }

    const phone = parsePhone(parsed.data.phone, parsed.data.region);
    if (!phone) {
      return {
        status: existing ? "sent" : "idle",
        maskedNumber: existing ? maskE164(existing.phoneE164) : null,
        sendsRemaining: Math.max(MAX_SENDS - (existing?.sendsCount ?? 0), 0),
        cooldownUntil: null,
        supportReference: null,
        error:
          "That doesn't look like a valid phone number for the selected country.",
      };
    }

    phoneE164 = phone.e164;
    phoneHash = phone.hash;
  } else if (existing) {
    phoneE164 = existing.phoneE164;
    phoneHash = existing.phoneHash;
  } else {
    return {
      status: "idle",
      maskedNumber: null,
      sendsRemaining: MAX_SENDS,
      cooldownUntil: null,
      supportReference: null,
      error: "Enter a valid phone number.",
    };
  }

  const taken = await isPhoneHashTaken(phoneHash, user.id);
  if (taken) {
    return {
      status: "idle",
      maskedNumber: null,
      sendsRemaining: Math.max(MAX_SENDS - (existing?.sendsCount ?? 0), 0),
      cooldownUntil: null,
      supportReference: null,
      error: "An account already exists for this phone number.",
    };
  }

  const sendsSoFar = existing?.sendsCount ?? 0;

  if (sendsSoFar >= MAX_SENDS) {
    const reference = await lockAndOpenTicket(user.id, maskE164(phoneE164));
    return {
      status: "locked",
      maskedNumber: maskE164(phoneE164),
      sendsRemaining: 0,
      cooldownUntil: null,
      supportReference: reference,
      error: null,
    };
  }

  if (existing?.lastSentAt) {
    const elapsed = Date.now() - existing.lastSentAt.getTime();
    if (elapsed < RESEND_COOLDOWN_MS) {
      const cooldownUntil = existing.lastSentAt.getTime() + RESEND_COOLDOWN_MS;
      const waitSeconds = Math.ceil((cooldownUntil - Date.now()) / 1000);
      return {
        status: "sent",
        maskedNumber: maskE164(phoneE164),
        sendsRemaining: Math.max(MAX_SENDS - sendsSoFar, 0),
        cooldownUntil,
        supportReference: null,
        error: `Please wait ${waitSeconds}s before requesting another code.`,
      };
    }
  }

  const code = generateCode();
  const expiresAt = new Date(Date.now() + CODE_TTL_MS);

  try {
    await sendVerificationSms(phoneE164, code);
  } catch (err) {
    console.error(
      `[onboarding] Failed to send verification SMS for user ${user.id}:`,
      err instanceof Error ? err.message : err
    );
    return {
      status: existing ? "sent" : "idle",
      maskedNumber: existing ? maskE164(phoneE164) : null,
      sendsRemaining: Math.max(MAX_SENDS - sendsSoFar, 0),
      cooldownUntil: null,
      supportReference: null,
      error: "We couldn't send a code to that number. Please try again.",
    };
  }

  const newSendsCount = await recordPhoneCodeSent({
    workosId: user.id,
    phoneHash,
    phoneE164,
    codeHash: hashCode(code),
    expiresAt,
  });

  return {
    status: "sent",
    maskedNumber: maskE164(phoneE164),
    sendsRemaining: Math.max(MAX_SENDS - newSendsCount, 0),
    cooldownUntil: Date.now() + RESEND_COOLDOWN_MS,
    supportReference: null,
    error: null,
  };
}

const verifySchema = z.object({
  code: z
    .string()
    .trim()
    .regex(/^\d{6}$/, "Enter the 6-digit code"),
});

export type VerifyFormState = {
  status: "code" | "verified" | "locked";
  sendsRemaining: number;
  supportReference: string | null;
  error: string | null;
};

export async function verifyPhoneCode(
  _prevState: VerifyFormState,
  formData: FormData
): Promise<VerifyFormState> {
  const { user } = await withAuth({ ensureSignedIn: true });

  const verification = await getPhoneVerification(user.id);
  if (!verification) {
    return {
      status: "code",
      sendsRemaining: MAX_SENDS,
      supportReference: null,
      error: "Request a code to continue.",
    };
  }

  const sendsRemaining = Math.max(MAX_SENDS - verification.sendsCount, 0);
  const sendsExhausted = verification.sendsCount >= MAX_SENDS;
  const masked = maskE164(verification.phoneE164);

  if (verification.lockedAt) {
    const reference = await lockAndOpenTicket(user.id, masked);
    return {
      status: "locked",
      sendsRemaining: 0,
      supportReference: reference,
      error: null,
    };
  }

  const parsed = verifySchema.safeParse({ code: formData.get("code") });
  if (!parsed.success) {
    return {
      status: "code",
      sendsRemaining,
      supportReference: null,
      error: "Enter the 6-digit code.",
    };
  }

  if (!verification.codeHash || !verification.expiresAt) {
    if (sendsExhausted) {
      const reference = await lockAndOpenTicket(user.id, masked);
      return {
        status: "locked",
        sendsRemaining: 0,
        supportReference: reference,
        error: null,
      };
    }
    return {
      status: "code",
      sendsRemaining,
      supportReference: null,
      error: "That code is no longer valid. Request a new one.",
    };
  }

  if (verification.expiresAt.getTime() < Date.now()) {
    if (sendsExhausted) {
      const reference = await lockAndOpenTicket(user.id, masked);
      return {
        status: "locked",
        sendsRemaining: 0,
        supportReference: reference,
        error: null,
      };
    }
    await clearPhoneVerificationCode(user.id);
    return {
      status: "code",
      sendsRemaining,
      supportReference: null,
      error: "Your code has expired. Request a new one.",
    };
  }

  if (verification.attempts >= MAX_VERIFY_ATTEMPTS) {
    if (sendsExhausted) {
      const reference = await lockAndOpenTicket(user.id, masked);
      return {
        status: "locked",
        sendsRemaining: 0,
        supportReference: reference,
        error: null,
      };
    }
    await clearPhoneVerificationCode(user.id);
    return {
      status: "code",
      sendsRemaining,
      supportReference: null,
      error: "Too many attempts on that code. Request a new one.",
    };
  }

  if (!codesMatch(parsed.data.code, verification.codeHash)) {
    const attempts = await incrementPhoneVerificationAttempts(user.id);
    const codeSpent = attempts >= MAX_VERIFY_ATTEMPTS;

    if (codeSpent) {
      if (sendsExhausted) {
        const reference = await lockAndOpenTicket(user.id, masked);
        return {
          status: "locked",
          sendsRemaining: 0,
          supportReference: reference,
          error: null,
        };
      }
      await clearPhoneVerificationCode(user.id);
      return {
        status: "code",
        sendsRemaining,
        supportReference: null,
        error: "Too many attempts on that code. Request a new one.",
      };
    }

    const triesLeft = MAX_VERIFY_ATTEMPTS - attempts;
    return {
      status: "code",
      sendsRemaining,
      supportReference: null,
      error: `Incorrect code. ${triesLeft} ${triesLeft === 1 ? "try" : "tries"} left on this code.`,
    };
  }

  const taken = await isPhoneHashTaken(verification.phoneHash, user.id);
  if (taken) {
    return {
      status: "code",
      sendsRemaining,
      supportReference: null,
      error: "An account already exists for this phone number.",
    };
  }

  const updated = await setUserPhoneVerified({
    workosId: user.id,
    phoneHash: verification.phoneHash,
  });

  if (!updated) {
    return {
      status: "code",
      sendsRemaining,
      supportReference: null,
      error: "We couldn't verify your phone. Please try again.",
    };
  }

  await clearPhoneVerificationCode(user.id);
  return {
    status: "verified",
    sendsRemaining,
    supportReference: null,
    error: null,
  };
}

export type PlanFormState = {
  error: string | null;
};

export async function selectOnboardingPlan(
  _prevState: PlanFormState,
  formData: FormData
): Promise<PlanFormState> {
  const { user } = await withAuth({ ensureSignedIn: true });

  const dbUser = await getUserByWorkosId(user.id);
  if (!dbUser) {
    return { error: "Account not found. Please sign in again." };
  }

  if (!dbUser.firstName || !dbUser.lastName || !dbUser.country) {
    return { error: "Complete your profile before choosing a plan." };
  }

  if (!dbUser.phoneVerifiedAt || !dbUser.phoneHash) {
    return { error: "Verify your phone number before choosing a plan." };
  }

  const slug = formData.get("plan");
  if (typeof slug !== "string") {
    return { error: "Select a plan to continue." };
  }

  const plan = getPlanBySlug(slug);
  if (!plan) {
    return { error: "Select a valid plan to continue." };
  }

  await completeOnboarding(user.id);

  if (plan.slug === "free") {
    redirect("/dashboard");
  }

  redirect(`/api/checkout?priceId=${encodeURIComponent(plan.stripePriceId)}`);
}
