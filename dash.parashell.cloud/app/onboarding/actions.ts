"use server";

import { redirect } from "next/navigation";
import { z } from "zod";
import { withAuth, getWorkOS } from "@workos-inc/authkit-nextjs";
import { saveOnboardingProfile, getUserByWorkosId } from "@/lib/user";
import { isValidCountryCode } from "@/lib/countries";
import { verifyHcaptchaToken } from "@/lib/hcaptcha";
import { getPlanBySlug } from "@/lib/plans";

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
  formData: FormData,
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
      err instanceof Error ? err.message : err,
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

export type PlanFormState = {
  error: string | null;
};

export async function selectOnboardingPlan(
  _prevState: PlanFormState,
  formData: FormData,
): Promise<PlanFormState> {
  const { user } = await withAuth({ ensureSignedIn: true });

  const dbUser = await getUserByWorkosId(user.id);
  if (!dbUser) {
    return { error: "Account not found. Please sign in again." };
  }

  if (!dbUser.firstName || !dbUser.lastName || !dbUser.country) {
    return { error: "Complete your profile before choosing a plan." };
  }

  const slug = formData.get("plan");
  if (typeof slug !== "string") {
    return { error: "Select a plan to continue." };
  }

  const plan = getPlanBySlug(slug);
  if (!plan) {
    return { error: "Select a valid plan to continue." };
  }

  redirect(`/api/checkout?priceId=${encodeURIComponent(plan.stripePriceId)}`);
}
