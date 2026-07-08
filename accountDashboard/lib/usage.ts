import {
  extractBearerToken,
  verifyWorkosAccessToken,
} from "@/lib/access-token";
import {
  fetchUserUsage,
  LangfuseConfigError,
  LangfuseRequestError,
} from "@/lib/langfuse";

const DEFAULT_WINDOW_MS = 30 * 24 * 60 * 60 * 1000;
const MAX_WINDOW_MS = 366 * 24 * 60 * 60 * 1000;

type UsageWindow = {
  from: string;
  to: string;
};

function jsonError(error: string, description: string, status: number) {
  return Response.json(
    { error, error_description: description },
    {
      status,
      headers: {
        "Cache-Control": "no-store",
        "WWW-Authenticate": 'Bearer realm="parashell", error="' + error + '"',
      },
    },
  );
}

function parseTimestamp(value: unknown): number | null {
  if (typeof value !== "string" || value.trim().length === 0) {
    return null;
  }
  const parsed = Date.parse(value);
  return Number.isNaN(parsed) ? null : parsed;
}

async function readRequestedWindow(request: Request): Promise<UsageWindow> {
  const url = new URL(request.url);
  let fromRaw: unknown = url.searchParams.get("from");
  let toRaw: unknown = url.searchParams.get("to");

  const contentType = request.headers.get("content-type") ?? "";
  if (contentType.includes("application/json")) {
    try {
      const body = await request.json();
      if (body && typeof body === "object") {
        const record = body as Record<string, unknown>;
        fromRaw = record.from ?? fromRaw;
        toRaw = record.to ?? toRaw;
      }
    } catch {
      // Absent or malformed body falls back to the default window.
    }
  }

  const now = Date.now();
  let to = parseTimestamp(toRaw) ?? now;
  let from = parseTimestamp(fromRaw) ?? to - DEFAULT_WINDOW_MS;

  if (from > to) {
    [from, to] = [to, from];
  }
  if (to - from > MAX_WINDOW_MS) {
    from = to - MAX_WINDOW_MS;
  }

  return {
    from: new Date(from).toISOString(),
    to: new Date(to).toISOString(),
  };
}

export async function handleUsageQuery(request: Request): Promise<Response> {
  const token = extractBearerToken(request.headers.get("authorization"));

  if (!token) {
    return jsonError(
      "invalid_request",
      "An Authorization header with a Bearer token is required",
      401,
    );
  }

  const claims = await verifyWorkosAccessToken(token);

  if (!claims || typeof claims.sub !== "string" || claims.sub.length === 0) {
    return jsonError(
      "invalid_token",
      "The access token is invalid or has expired",
      401,
    );
  }

  const userId = claims.sub;
  const window = await readRequestedWindow(request);

  try {
    const usage = await fetchUserUsage(userId, window.from, window.to);
    return Response.json(usage, {
      headers: {
        "Cache-Control": "no-store",
      },
    });
  } catch (err) {
    if (err instanceof LangfuseConfigError) {
      console.error("[usage] Langfuse is not configured:", err.message);
      return jsonError(
        "server_error",
        "Usage analytics are not configured",
        500,
      );
    }
    if (err instanceof LangfuseRequestError) {
      console.error(
        "[usage] Langfuse request failed:",
        err.status,
        err.message,
      );
      return jsonError(
        "upstream_error",
        "Usage analytics are temporarily unavailable",
        502,
      );
    }
    console.error(
      "[usage] Unexpected failure resolving usage:",
      err instanceof Error ? err.message : err,
    );
    return jsonError("server_error", "Failed to resolve usage", 500);
  }
}
