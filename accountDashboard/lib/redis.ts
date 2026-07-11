import { Redis } from "@upstash/redis";

let cached: Redis | null = null;
let resolved = false;

export function getRedis(): Redis | null {
  if (resolved) {
    return cached;
  }
  resolved = true;

  const url = process.env.UPSTASH_REDIS_REST_URL?.trim();
  const token = process.env.UPSTASH_REDIS_REST_TOKEN?.trim();
  if (!url || !token) {
    cached = null;
    return null;
  }

  cached = new Redis({ url, token });
  return cached;
}
