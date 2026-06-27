"use server";

import { revalidatePath } from "next/cache";
import { withAuth } from "@workos-inc/authkit-nextjs";
import { revokeDeviceSession } from "@/lib/sessions";

export type RevokeSessionResult = {
  ok: boolean;
  error?: string;
};

export async function revokeSession(
  sessionId: string,
): Promise<RevokeSessionResult> {
  const { user } = await withAuth({ ensureSignedIn: true });

  if (typeof sessionId !== "string" || sessionId.length === 0) {
    return { ok: false, error: "Missing session identifier." };
  }

  const revoked = await revokeDeviceSession(user.id, sessionId);
  if (!revoked) {
    return {
      ok: false,
      error: "We couldn't revoke that session. Please try again.",
    };
  }

  revalidatePath("/dashboard/settings");
  return { ok: true };
}
