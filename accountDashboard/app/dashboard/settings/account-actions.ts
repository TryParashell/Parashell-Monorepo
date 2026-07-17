"use server";

import { withAuth, getWorkOS, signOut } from "@workos-inc/authkit-nextjs";
import { revokeAllDeviceSessions } from "@/lib/sessions";
import { getUserByWorkosId, deleteUserData } from "@/lib/user";
import { getStripe } from "@/lib/stripe";

export type AccountActionResult = {
  ok: boolean;
  error?: string;
};

const DELETE_CONFIRMATION = "Delete my account";

export async function signOutAllSessions(): Promise<AccountActionResult> {
  const { accessToken } = await withAuth({ ensureSignedIn: true });

  const revoked = await revokeAllDeviceSessions(accessToken);
  if (!revoked) {
    return {
      ok: false,
      error: "We couldn't sign out every session. Please try again.",
    };
  }

  await signOut();
  return { ok: true };
}

export async function deleteAccount(
  confirmation: string,
): Promise<AccountActionResult> {
  const { user } = await withAuth({ ensureSignedIn: true });

  if (confirmation !== DELETE_CONFIRMATION) {
    return {
      ok: false,
      error: `Type "${DELETE_CONFIRMATION}" exactly to confirm.`,
    };
  }

  const dbUser = await getUserByWorkosId(user.id);
  const stripeCustomerId = dbUser?.stripeCustomerId ?? null;

  try {
    await deleteUserData(user.id, stripeCustomerId);
  } catch (err) {
    console.error(
      "[account] Failed to purge user data:",
      err instanceof Error ? err.message : err,
    );
    return {
      ok: false,
      error: "We couldn't delete your data. Please try again.",
    };
  }

  if (stripeCustomerId) {
    try {
      const stripe = await getStripe();
      await stripe.customers.del(stripeCustomerId);
    } catch (err) {
      console.error(
        `[account] Failed to delete Stripe customer ${stripeCustomerId}:`,
        err instanceof Error ? err.message : err,
      );
      return {
        ok: false,
        error: "We couldn't delete your billing account. Please try again.",
      };
    }
  }

  try {
    await getWorkOS().userManagement.deleteUser(user.id);
  } catch (err) {
    console.error(
      "[account] Failed to delete WorkOS user:",
      err instanceof Error ? err.message : err,
    );
    return {
      ok: false,
      error: "We couldn't delete your login. Please try again.",
    };
  }

  await signOut();
  return { ok: true };
}
