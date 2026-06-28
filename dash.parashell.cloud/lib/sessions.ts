import { getWorkOS } from "@workos-inc/authkit-nextjs";

export type DeviceSession = {
  id: string;
  application: string;
  ipAddress: string | null;
  lastActiveAt: string;
  firstActiveAt: string;
};

type WorkOsSession = {
  id: string;
  client_id?: string;
  ip_address?: string | null;
  status?: string;
  created_at?: string;
  updated_at?: string;
};

function applicationName(clientId: string | undefined): string {
  const desktopClientId = process.env.WORKOS_DESKTOP_CLIENT_ID;
  if (clientId && desktopClientId && clientId === desktopClientId) {
    return "Desktop";
  }
  return "Web";
}

async function fetchRawSessions(userId: string): Promise<WorkOsSession[]> {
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
  userId: string,
): Promise<DeviceSession[]> {
  if (!userId) {
    return [];
  }

  let sessions: WorkOsSession[];
  try {
    sessions = await fetchRawSessions(userId);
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
    .map((session) => ({
      id: session.id,
      application: applicationName(session.client_id),
      ipAddress: session.ip_address ?? null,
      lastActiveAt: session.updated_at ?? session.created_at ?? now,
      firstActiveAt: session.created_at ?? session.updated_at ?? now,
    }))
    .sort(
      (a, b) =>
        new Date(b.lastActiveAt).getTime() - new Date(a.lastActiveAt).getTime(),
    );
}

export async function revokeDeviceSession(
  userId: string,
  sessionId: string,
): Promise<boolean> {
  if (!userId || !sessionId) {
    return false;
  }

  let sessions: WorkOsSession[];
  try {
    sessions = await fetchRawSessions(userId);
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
