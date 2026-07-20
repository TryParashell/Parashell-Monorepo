import { authenticateRequest } from "@/lib/auth/access-token";
import {
  EPHEMERAL_USER_TOKEN_HEADER,
  mintEphemeralServiceToken,
} from "@/lib/auth/ephemeral-token";
import { resolveEphemeralUrl } from "@/lib/hostcontrol";
import { captureError } from "@/lib/observability";

export const runtime = "edge";
export const maxDuration = 30;

type OffloadBody = {
  data_url?: unknown;
  data?: unknown;
  content_type?: unknown;
};

function isPlainObject(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

export async function POST(req: Request) {
  const auth = await authenticateRequest(req);
  if (!auth.ok) {
    return auth.response;
  }

  let endpoint: string;
  try {
    endpoint = await resolveEphemeralUrl();
  } catch (err) {
    captureError(err, { route: "offload", op: "resolve-ephemeral-url" });
    return Response.json(
      {
        error: `Could not resolve the ephemeral service from HostControl: ${
          err instanceof Error ? err.message : String(err)
        }`,
      },
      { status: 503 },
    );
  }

  let parsedBody: unknown;
  try {
    parsedBody = await req.json();
  } catch {
    return Response.json({ error: "Invalid JSON body." }, { status: 400 });
  }

  if (!isPlainObject(parsedBody)) {
    return Response.json({ error: "Body must be an object." }, { status: 400 });
  }

  const body = parsedBody as OffloadBody;
  const hasDataUrl =
    typeof body.data_url === "string" && body.data_url.length > 0;
  const hasData = typeof body.data === "string" && body.data.length > 0;
  if (!hasDataUrl && !hasData) {
    return Response.json(
      { error: "Either data_url or data is required." },
      { status: 400 },
    );
  }

  if (hasDataUrl && !(body.data_url as string).startsWith("data:")) {
    return Response.json(
      { error: "data_url must be a data: URL." },
      { status: 400 },
    );
  }

  const forwarded = hasDataUrl
    ? { data_url: body.data_url }
    : {
        data: body.data,
        content_type:
          typeof body.content_type === "string" && body.content_type.length > 0
            ? body.content_type
            : "application/octet-stream",
      };

  const headers: Record<string, string> = {
    "content-type": "application/json",
  };

  let serviceToken: string;
  try {
    serviceToken = await mintEphemeralServiceToken(auth.userId);
  } catch (err) {
    captureError(err, { route: "offload", op: "mint-service-token" });
    return Response.json(
      { error: "Offload service authentication is not configured." },
      { status: 503 },
    );
  }
  headers["authorization"] = `Bearer ${serviceToken}`;
  headers[EPHEMERAL_USER_TOKEN_HEADER] = auth.token;

  const timeoutRaw = Number.parseFloat(
    process.env.EPHEMERAL_TIMEOUT_SECONDS ?? "",
  );
  const timeoutMs =
    Number.isFinite(timeoutRaw) && timeoutRaw > 0
      ? Math.round(timeoutRaw * 1000)
      : 30000;

  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);

  try {
    const response = await fetch(`${endpoint}/offload`, {
      method: "POST",
      headers,
      body: JSON.stringify(forwarded),
      cache: "no-store",
      signal: controller.signal,
    });
    if (!response.ok) {
      const passthrough = response.status === 413 || response.status === 415;
      let detail = `Ephemeral service returned ${response.status}.`;
      try {
        const upstream = (await response.json()) as {
          detail?: unknown;
          error?: unknown;
        };
        if (typeof upstream.detail === "string" && upstream.detail.length > 0) {
          detail = upstream.detail;
        } else if (
          typeof upstream.error === "string" &&
          upstream.error.length > 0
        ) {
          detail = upstream.error;
        }
      } catch {
        detail = `Ephemeral service returned ${response.status}.`;
      }
      return Response.json(
        { error: detail },
        { status: passthrough ? response.status : 502 },
      );
    }
    const parsed = (await response.json()) as { url?: unknown };
    if (typeof parsed.url !== "string" || parsed.url.length === 0) {
      return Response.json(
        { error: "Ephemeral service returned no url." },
        { status: 502 },
      );
    }
    return Response.json({ url: parsed.url });
  } catch (err) {
    captureError(err, { route: "offload", op: "forward" });
    return Response.json(
      {
        error: `Failed to reach ephemeral service: ${
          err instanceof Error ? err.message : String(err)
        }`,
      },
      { status: 502 },
    );
  } finally {
    clearTimeout(timer);
  }
}
