import { getWorkOS } from "@workos-inc/authkit-nextjs";
import { verifyWorkosAccessToken } from "@/lib/access-token";

export type ApplicationType = "Desktop" | "Web";

export type DeviceSession = {
  id: string;
  application: ApplicationType;
  ipAddress: string | null;
  lastActiveAt: string;
  firstActiveAt: string;
};

type WorkOsSession = {
  id: string;
  client_id?: string | null;
  ip_address?: string | null;
  status?: string;
  created_at?: string;
  updated_at?: string;
};

type SessionIdentity = {
  userId: string;
  currentSessionId: string | null;
  currentClientId: string | null;
};

function desktopClientId(): string | null {
  return process.env.WORKOS_DESKTOP_CLIENT_ID?.trim() || null;
}

function applicationForClientId(
  clientId: string | null | undefined,
): ApplicationType {
  const desktop = desktopClientId();
  if (desktop && clientId && clientId === desktop) {
    return "Desktop";
  }
  return "Web";
}

async function resolveIdentity(
  accessToken: string,
): Promise<SessionIdentity | null> {
  const claims = await verifyWorkosAccessToken(accessToken);
  if (!claims || typeof claims.sub !== "string" || claims.sub.length === 0) {
    return null;
  }
  return {
    userId: claims.sub,
    currentSessionId: typeof claims.sid === "string" ? claims.sid : null,
    currentClientId:
      typeof claims.client_id === "string" ? claims.client_id : null,
  };
}

async function fetchUserSessions(userId: string): Promise<WorkOsSession[]> {
  const apiKey = process.env.WORKOS_API_KEY;
  if (!apiKey) {
    return [];
  }

  const response = await fetch(
    `https://api.workos.com/user_management/users/${encodeURIComponent(
      userId,
    )}/sessions?limit=100`,
    {
      headers: {
        Authorization: `Bearer ${apiKey}`,
        Accept: "application/json",
      },
      cache: "no-store",
    },
  );

  if (!response.ok) {
    console.error(`[sessions] Failed to list sessions: ${response.status}`);
    return [];
  }

  const body = (await response.json()) as { data?: WorkOsSession[] };
  return Array.isArray(body.data) ? body.data : [];
}

export async function listDeviceSessions(
  accessToken: string,
): Promise<DeviceSession[]> {
  if (!accessToken) {
    return [];
  }

  const identity = await resolveIdentity(accessToken);
  if (!identity) {
    return [];
  }

  let sessions: WorkOsSession[];
  try {
    sessions = await fetchUserSessions(identity.userId);
  } catch (err) {
    console.error(
      "[sessions] Failed to list sessions:",
      err instanceof Error ? err.message : err,
    );
    return [];
  }

  const now = new Date().toISOString();
  return sessions
    .filter((session) => session.status === "active")
    .map((session) => {
      const clientId =
        session.id === identity.currentSessionId && identity.currentClientId
          ? identity.currentClientId
          : session.client_id;
      return {
        id: session.id,
        application: applicationForClientId(clientId),
        ipAddress: session.ip_address ?? null,
        lastActiveAt: session.updated_at ?? session.created_at ?? now,
        firstActiveAt: session.created_at ?? session.updated_at ?? now,
      };
    })
    .sort(
      (a, b) =>
        new Date(b.lastActiveAt).getTime() - new Date(a.lastActiveAt).getTime(),
    );
}

export async function revokeDeviceSession(
  accessToken: string,
  sessionId: string,
): Promise<boolean> {
  if (!accessToken || !sessionId) {
    return false;
  }

  const identity = await resolveIdentity(accessToken);
  if (!identity) {
    return false;
  }

  let sessions: WorkOsSession[];
  try {
    sessions = await fetchUserSessions(identity.userId);
  } catch (err) {
    console.error(
      "[sessions] Failed to verify session ownership:",
      err instanceof Error ? err.message : err,
    );
    return false;
  }

  const ownsSession = sessions.some((session) => session.id === sessionId);
  if (!ownsSession) {
    return false;
  }

  try {
    await getWorkOS().userManagement.revokeSession({ sessionId });
    return true;
  } catch (err) {
    console.error(
      "[sessions] Failed to revoke session:",
      err instanceof Error ? err.message : err,
    );
    return false;
  }
}
