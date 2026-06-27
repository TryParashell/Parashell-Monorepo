"use server";

import { redirect } from "next/navigation";
import { z } from "zod";
import { withAuth, getWorkOS, signOut } from "@workos-inc/authkit-nextjs";
import { saveOnboardingProfile, getUserByWorkosId } from "@/lib/user";

function isWorkosUserNotFound(err: unknown): boolean {
  if (!err || typeof err !== "object") {
    return false;
  }
  const status = (err as { status?: number }).status;
  const code = (err as { code?: string }).code;
  const message = err instanceof Error ? err.message : String(err);
  return (
    status === 404 ||
    code === "entity_not_found" ||
    /user not found/i.test(message)
  );
}
import { isProfileComplete } from "@/lib/onboarding";
import { isValidCountryCode } from "@/lib/countries";
import { isValidTitle } from "@/lib/titles";
import { verifyHcaptchaToken } from "@/lib/hcaptcha";
import { getPlanBySlug } from "@/lib/plans";

function capitalizeName(value: string): string {
  return value
    .split(" ")
    .map((part) => (part ? part.charAt(0).toUpperCase() + part.slice(1) : part))
    .join(" ");
}

const profileSchema = z.object({
  title: z
    .string()
    .trim()
    .refine((value) => isValidTitle(value), "Select a title"),
  firstName: z
    .string()
    .trim()
    .min(1, "First name is required")
    .max(255, "First name is too long")
    .transform(capitalizeName),
  lastName: z
    .string()
    .trim()
    .min(1, "Last name is required")
    .max(255, "Last name is too long")
    .transform(capitalizeName),
  country: z
    .string()
    .trim()
    .toUpperCase()
    .refine((value) => isValidCountryCode(value), "Select a valid country"),
});

export type ProfileFormState = {
  ok: boolean;
  errors: {
    title?: string;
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

  const titleRaw = formData.get("title");
  const parsed = profileSchema.safeParse({
    title: typeof titleRaw === "string" ? titleRaw : "",
    firstName: formData.get("firstName"),
    lastName: formData.get("lastName"),
    country: formData.get("country"),
  });

  if (!parsed.success) {
    const fieldErrors = parsed.error.flatten().fieldErrors;
    return {
      ok: false,
      errors: {
        title: fieldErrors.title?.[0],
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

  const { title, firstName, lastName, country } = parsed.data;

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
    if (isWorkosUserNotFound(err)) {
      await signOut();
    }
    return {
      ok: false,
      errors: {
        form: "We couldn't save your details. Please try again.",
      },
    };
  }

  const saved = await saveOnboardingProfile({
    workosId: user.id,
    title,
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

  const appUser = await getUserByWorkosId(user.id);
  if (!appUser) {
    return { error: "Account not found. Please sign in again." };
  }

  if (
    !isProfileComplete({
      firstName: user.firstName,
      lastName: user.lastName,
      country: appUser.country,
    })
  ) {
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
