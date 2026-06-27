import { getWorkOS } from "@workos-inc/authkit-nextjs";
import { UAParser } from "ua-parser-js";

export type DeviceKind = "Web" | "Desktop";

export type DeviceSession = {
  id: string;
  kind: DeviceKind;
  ipAddress: string | null;
  lastActiveAt: string;
  firstActiveAt: string;
};

const WEB_BROWSERS = [
  "chrome",
  "chromium",
  "firefox",
  "safari",
  "mobile safari",
  "edge",
  "opera",
  "samsung",
  "webkit",
  "yandex",
  "brave",
  "vivaldi",
  "duckduckgo",
  "internet explorer",
  "ie",
];

function classifyDevice(userAgent: string | null | undefined): DeviceKind {
  if (!userAgent) {
    return "Desktop";
  }
  const { browser } = UAParser(userAgent);
  const name = (browser.name ?? "").toLowerCase();
  if (!name || name.includes("electron")) {
    return "Desktop";
  }
  return WEB_BROWSERS.some((candidate) => name.includes(candidate))
    ? "Web"
    : "Desktop";
}

async function fetchSessions(userId: string) {
  const result = await getWorkOS().userManagement.listSessions(userId, {
    limit: 100,
  });
  return result.data;
}

export async function listDeviceSessions(
  userId: string,
): Promise<DeviceSession[]> {
  if (!userId) {
    return [];
  }

  let sessions;
  try {
    sessions = await fetchSessions(userId);
  } catch (err) {
    console.error(
      "[sessions] Failed to list sessions:",
      err instanceof Error ? err.message : err,
    );
    return [];
  }

  return sessions
    .filter((session) => session.status === "active")
    .map((session) => ({
      id: session.id,
      kind: classifyDevice(session.userAgent),
      ipAddress: session.ipAddress ?? null,
      lastActiveAt: session.updatedAt,
      firstActiveAt: session.createdAt,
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

  let sessions;
  try {
    sessions = await fetchSessions(userId);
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
