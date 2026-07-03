"use client";

import { useEffect, useState } from "react";
import { Style, Avatar as DicebearAvatar } from "@dicebear/core";
import identiconDefinition from "@dicebear/styles/identicon.json";

import { Avatar, AvatarImage, AvatarFallback } from "@/components/ui/avatar";

const identiconStyle = new Style(identiconDefinition);

function isValidImageUrl(url: string | null | undefined): url is string {
  if (!url) {
    return false;
  }
  try {
    const parsed = new URL(url);
    return parsed.protocol === "http:" || parsed.protocol === "https:";
  } catch {
    return false;
  }
}

async function emailToSeed(email: string): Promise<string> {
  const normalized = email.trim().toLowerCase();
  const bytes = new TextEncoder().encode(normalized);
  const digest = await crypto.subtle.digest("SHA-256", bytes);
  return Array.from(new Uint8Array(digest))
    .map((byte) => byte.toString(16).padStart(2, "0"))
    .join("");
}

function buildIdenticon(seed: string): string {
  return new DicebearAvatar(identiconStyle, { seed, size: 128 }).toDataUri();
}

export function ProfileAvatar({
  email,
  profilePictureUrl,
  name,
  initials,
  className,
  fallbackClassName,
  size = "default",
}: {
  email: string;
  profilePictureUrl?: string | null;
  name: string;
  initials: string;
  className?: string;
  fallbackClassName?: string;
  size?: "default" | "sm" | "lg";
}) {
  const hasPhoto = isValidImageUrl(profilePictureUrl);
  const [identicon, setIdenticon] = useState<{
    email: string;
    uri: string;
  } | null>(null);

  useEffect(() => {
    if (hasPhoto || !email) {
      return;
    }

    let active = true;
    emailToSeed(email)
      .then((seed) => {
        if (active) {
          setIdenticon({ email, uri: buildIdenticon(seed) });
        }
      })
      .catch((err) => {
        console.error(
          "[profile-avatar] Failed to build identicon:",
          err instanceof Error ? err.message : err,
        );
      });

    return () => {
      active = false;
    };
  }, [email, hasPhoto]);

  const identiconUri =
    !hasPhoto && identicon?.email === email ? identicon.uri : null;
  const src = hasPhoto ? profilePictureUrl : identiconUri;

  return (
    <Avatar className={className} size={size}>
      {src && <AvatarImage src={src} alt={name} />}
      <AvatarFallback className={fallbackClassName}>{initials}</AvatarFallback>
    </Avatar>
  );
}
