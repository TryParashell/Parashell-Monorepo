export type ParashellUser = {
  sub: string;
  email: string;
  name: string;
  profilePictureUrl: string;
};

export type ParashellSession = {
  accessToken: string;
  user: ParashellUser;
};

function asString(value: unknown): string {
  return typeof value === "string" ? value : "";
}

export function parseSessionPayload(payload: string): ParashellSession | null {
  if (typeof payload !== "string" || payload.length === 0) {
    return null;
  }

  let data: unknown;
  try {
    data = JSON.parse(payload);
  } catch {
    return null;
  }

  if (typeof data !== "object" || data === null) {
    return null;
  }

  const record = data as Record<string, unknown>;
  const accessToken = asString(record.accessToken);
  if (accessToken.length === 0) {
    return null;
  }

  const userRecord =
    typeof record.user === "object" && record.user !== null
      ? (record.user as Record<string, unknown>)
      : {};

  const sub = asString(userRecord.sub);
  if (sub.length === 0) {
    return null;
  }

  return {
    accessToken,
    user: {
      sub,
      email: asString(userRecord.email),
      name: asString(userRecord.name),
      profilePictureUrl: asString(userRecord.profilePictureUrl),
    },
  };
}

export function userInitials(user: ParashellUser): string {
  const source = user.name.trim() || user.email.trim();
  if (source.length === 0) {
    return "?";
  }

  const parts = source.split(/\s+/).filter((part) => part.length > 0);
  if (parts.length >= 2) {
    return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
  }

  return source.slice(0, 2).toUpperCase();
}
