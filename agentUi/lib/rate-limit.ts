import { Ratelimit } from "@upstash/ratelimit";
import { Redis } from "@upstash/redis";

import { captureError } from "@/lib/observability";

let cached: Ratelimit | null = null;
let resolved = false;

function getRateLimiter(): Ratelimit | null {
  if (resolved) {
    return cached;
  }
  resolved = true;

  const url = process.env.UPSTASH_REDIS_REST_URL;
  const token = process.env.UPSTASH_REDIS_REST_TOKEN;

  if (!url || !token || !url.startsWith("https://")) {
    console.warn(
      "[rate-limit] UPSTASH_REDIS_REST_URL/TOKEN are not configured with a " +
        "valid https URL; per-user rate limiting is disabled for this process.",
    );
    cached = null;
    return null;
  }

  cached = new Ratelimit({
    redis: new Redis({ url, token }),
    limiter: Ratelimit.slidingWindow(120, "1 m"),
    prefix: "parashell:agentui:ratelimit",
  });
  return cached;
}

async function hashIdentifier(value: string): Promise<string> {
  const digest = await crypto.subtle.digest(
    "SHA-256",
    new TextEncoder().encode(value),
  );
  return Array.from(new Uint8Array(digest))
    .map((byte) => byte.toString(16).padStart(2, "0"))
    .join("");
}

export async function enforceUserRateLimit(
  workosUserId: string,
): Promise<Response | null> {
  const limiter = getRateLimiter();
  if (!limiter) {
    return null;
  }

  const identifier = await hashIdentifier(workosUserId);

  let result: Awaited<ReturnType<Ratelimit["limit"]>>;
  try {
    result = await limiter.limit(identifier);
  } catch (err) {
    console.error(
      "[rate-limit] Upstash limit check failed; allowing the request:",
      err instanceof Error ? err.message : err,
    );
    captureError(err, { module: "rate-limit", op: "limit-check" });
    return null;
  }

  if (result.success) {
    return null;
  }

  return Response.json(
    { error: "Rate limit exceeded" },
    {
      status: 429,
      headers: {
        "Retry-After": String(
          Math.max(1, Math.ceil((result.reset - Date.now()) / 1000)),
        ),
        "X-RateLimit-Limit": String(result.limit),
        "X-RateLimit-Remaining": String(result.remaining),
        "X-RateLimit-Reset": String(result.reset),
      },
    },
  );
}
