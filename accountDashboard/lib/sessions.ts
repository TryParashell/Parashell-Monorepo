import { verifyWorkosAccessToken } from "@/lib/access-token";

export type DeviceSession = {
  id: string;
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

const SESSIONS_PAGE_SIZE = 100;

function workosApiKey(): string | null {
  return process.env.WORKOS_API_KEY?.trim() || null;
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

  const apiKey = workosApiKey();
  if (!apiKey) {
    console.error("[sessions] WORKOS_API_KEY is not set in the environment");
    return [];
  }

  const userId = await resolveUserId(accessToken);
  if (!userId) {
    return [];
  }

  const now = new Date().toISOString();
  const byId = new Map<string, DeviceSession>();

  let sessions: WorkOsSession[];
  try {
    sessions = await fetchAllSessions(userId, apiKey);
  } catch (err) {
    console.error(
      "[sessions] Failed to list sessions:",
      err instanceof Error ? err.message : err,
    );
    return [];
  }

  for (const session of sessions) {
    if (session.status !== "active" || byId.has(session.id)) {
      continue;
    }
    byId.set(session.id, {
      id: session.id,
      ipAddress: session.ip_address ?? null,
      lastActiveAt: session.updated_at ?? session.created_at ?? now,
      firstActiveAt: session.created_at ?? session.updated_at ?? now,
    });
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

  const apiKey = workosApiKey();
  if (!apiKey) {
    console.error("[sessions] WORKOS_API_KEY is not set in the environment");
    return false;
  }

  const userId = await resolveUserId(accessToken);
  if (!userId) {
    return false;
  }

  let sessions: WorkOsSession[];
  try {
    sessions = await fetchAllSessions(userId, apiKey);
  } catch (err) {
    console.error(
      "[sessions] Failed to verify session ownership:",
      err instanceof Error ? err.message : err,
    );
    return false;
  }

  if (!sessions.some((session) => session.id === sessionId)) {
    return false;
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

export async function revokeAllDeviceSessions(
  accessToken: string,
): Promise<boolean> {
  if (!accessToken) {
    return false;
  }

  const apiKey = workosApiKey();
  if (!apiKey) {
    console.error("[sessions] WORKOS_API_KEY is not set in the environment");
    return false;
  }

  const userId = await resolveUserId(accessToken);
  if (!userId) {
    return false;
  }

  let sessions: WorkOsSession[];
  try {
    sessions = await fetchAllSessions(userId, apiKey);
  } catch (err) {
    console.error(
      "[sessions] Failed to list sessions for revoke-all:",
      err instanceof Error ? err.message : err,
    );
    return false;
  }

  const activeIds = new Set<string>();
  for (const session of sessions) {
    if (session.status === "active") {
      activeIds.add(session.id);
    }
  }

  const results = await Promise.all(
    Array.from(activeIds).map(async (sessionId) => {
      try {
        const revoked = await revokeWithKey(sessionId, apiKey);
        if (!revoked) {
          console.error(
            `[sessions] Failed to revoke session during revoke-all: ${sessionId}`,
          );
        }
        return revoked;
      } catch (err) {
        console.error(
          "[sessions] Failed to revoke session during revoke-all:",
          err instanceof Error ? err.message : err,
        );
        return false;
      }
    }),
  );

  return results.every((revoked) => revoked);
}
