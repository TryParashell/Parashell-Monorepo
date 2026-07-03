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
  ip_address?: string | null;
  status?: string;
  created_at?: string;
  updated_at?: string;
};

type SessionListResponse = {
  data?: WorkOsSession[];
  list_metadata?: { after?: string | null };
};

type ApplicationCredential = {
  application: ApplicationType;
  apiKey: string;
};

const SESSIONS_PAGE_SIZE = 100;

function applicationCredentials(): ApplicationCredential[] {
  const credentials: ApplicationCredential[] = [];
  const webKey = process.env.WORKOS_API_KEY?.trim();
  if (webKey) {
    credentials.push({ application: "Web", apiKey: webKey });
  }
  const desktopKey = process.env.WORKOS_DESKTOP_API_KEY?.trim();
  if (desktopKey) {
    credentials.push({ application: "Desktop", apiKey: desktopKey });
  }
  return credentials;
}

async function fetchAllSessions(
  userId: string,
  apiKey: string,
): Promise<WorkOsSession[]> {
  const sessions: WorkOsSession[] = [];
  let after: string | null = null;

  do {
    const url = new URL(
      `https://api.workos.com/user_management/users/${encodeURIComponent(
        userId,
      )}/sessions`,
    );
    url.searchParams.set("limit", String(SESSIONS_PAGE_SIZE));
    if (after) {
      url.searchParams.set("after", after);
    }

    const response = await fetch(url, {
      headers: {
        Authorization: `Bearer ${apiKey}`,
        Accept: "application/json",
      },
      cache: "no-store",
    });

    if (!response.ok) {
      console.error(`[sessions] Failed to list sessions: ${response.status}`);
      break;
    }

    const body = (await response.json()) as SessionListResponse;
    if (Array.isArray(body.data)) {
      sessions.push(...body.data);
    }
    after = body.list_metadata?.after ?? null;
  } while (after);

  return sessions;
}

async function resolveUserId(accessToken: string): Promise<string | null> {
  const claims = await verifyWorkosAccessToken(accessToken);
  if (!claims || typeof claims.sub !== "string" || claims.sub.length === 0) {
    return null;
  }
  return claims.sub;
}

export async function listDeviceSessions(
  accessToken: string,
): Promise<DeviceSession[]> {
  if (!accessToken) {
    return [];
  }

  const userId = await resolveUserId(accessToken);
  if (!userId) {
    return [];
  }

  const now = new Date().toISOString();
  const byId = new Map<string, DeviceSession>();

  for (const { application, apiKey } of applicationCredentials()) {
    let sessions: WorkOsSession[];
    try {
      sessions = await fetchAllSessions(userId, apiKey);
    } catch (err) {
      console.error(
        `[sessions] Failed to list ${application} sessions:`,
        err instanceof Error ? err.message : err,
      );
      continue;
    }

    for (const session of sessions) {
      if (session.status !== "active" || byId.has(session.id)) {
        continue;
      }
      byId.set(session.id, {
        id: session.id,
        application,
        ipAddress: session.ip_address ?? null,
        lastActiveAt: session.updated_at ?? session.created_at ?? now,
        firstActiveAt: session.created_at ?? session.updated_at ?? now,
      });
    }
  }

  return Array.from(byId.values()).sort(
    (a, b) =>
      new Date(b.lastActiveAt).getTime() - new Date(a.lastActiveAt).getTime(),
  );
}

async function revokeWithKey(
  sessionId: string,
  apiKey: string,
): Promise<boolean> {
  const response = await fetch(
    "https://api.workos.com/user_management/sessions/revoke",
    {
      method: "POST",
      headers: {
        Authorization: `Bearer ${apiKey}`,
        Accept: "application/json",
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ session_id: sessionId }),
      cache: "no-store",
    },
  );
  return response.ok;
}

export async function revokeDeviceSession(
  accessToken: string,
  sessionId: string,
): Promise<boolean> {
  if (!accessToken || !sessionId) {
    return false;
  }

  const userId = await resolveUserId(accessToken);
  if (!userId) {
    return false;
  }

  for (const { application, apiKey } of applicationCredentials()) {
    let sessions: WorkOsSession[];
    try {
      sessions = await fetchAllSessions(userId, apiKey);
    } catch (err) {
      console.error(
        `[sessions] Failed to verify ${application} session ownership:`,
        err instanceof Error ? err.message : err,
      );
      continue;
    }

    if (!sessions.some((session) => session.id === sessionId)) {
      continue;
    }

    try {
      return await revokeWithKey(sessionId, apiKey);
    } catch (err) {
      console.error(
        "[sessions] Failed to revoke session:",
        err instanceof Error ? err.message : err,
      );
      return false;
    }
  }

  return false;
}
