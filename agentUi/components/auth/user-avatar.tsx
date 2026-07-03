"use client";

import { useAuthStore } from "@/lib/auth/auth-store";
import { userInitials } from "@/lib/auth/session";
import { ProfileAvatar } from "@/components/auth/profile-avatar";

export function UserAvatar() {
  const session = useAuthStore((state) => state.session);

  if (!session) {
    return null;
  }

  return (
    <ProfileAvatar
      size="sm"
      email={session.user.email}
      profilePictureUrl={session.user.profilePictureUrl}
      name={session.user.name || session.user.email}
      initials={userInitials(session.user)}
    />
  );
}
