"use server";

import { revalidatePath } from "next/cache";
import { z } from "zod";
import { withAuth, getWorkOS } from "@workos-inc/authkit-nextjs";
import { updateUserProfile } from "@/lib/user";
import { isValidCountryCode } from "@/lib/countries";

function capitalizeName(value: string): string {
  return value
    .split(" ")
    .map((part) => (part ? part.charAt(0).toUpperCase() + part.slice(1) : part))
    .join(" ");
}

const profileSchema = z.object({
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

export type ProfileSettingsState = {
  status: "idle" | "success" | "error";
  errors: {
    firstName?: string;
    lastName?: string;
    country?: string;
    form?: string;
  };
};

export async function updateProfile(
  _prevState: ProfileSettingsState,
  formData: FormData,
): Promise<ProfileSettingsState> {
  const { user } = await withAuth({ ensureSignedIn: true });

  const parsed = profileSchema.safeParse({
    firstName: formData.get("firstName"),
    lastName: formData.get("lastName"),
    country: formData.get("country"),
  });

  if (!parsed.success) {
    const fieldErrors = parsed.error.flatten().fieldErrors;
    return {
      status: "error",
      errors: {
        firstName: fieldErrors.firstName?.[0],
        lastName: fieldErrors.lastName?.[0],
        country: fieldErrors.country?.[0],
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
      "[settings] Failed to update WorkOS user:",
      err instanceof Error ? err.message : err,
    );
    return {
      status: "error",
      errors: {
        form: "We couldn't update your profile. Please try again.",
      },
    };
  }

  const saved = await updateUserProfile({
    workosId: user.id,
    firstName,
    lastName,
    country,
  });

  if (!saved) {
    return {
      status: "error",
      errors: {
        form: "We couldn't save your details. Please try again.",
      },
    };
  }

  revalidatePath("/dashboard", "layout");

  return { status: "success", errors: {} };
}
