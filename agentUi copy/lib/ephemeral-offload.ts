import type { ModelMessage } from "ai";

import {
  EPHEMERAL_USER_TOKEN_HEADER,
  mintEphemeralServiceToken,
} from "@/lib/auth/ephemeral-token";
import { resolveEphemeralUrl } from "@/lib/hostcontrol";

export type EphemeralAuth = {
  sub: string;
  accessToken: string;
};

type OffloadConfig = {
  endpoint: string;
  minChars: number;
  timeoutMs: number;
};

type ImageRef = {
  key: "data" | "image";
  value: string;
  mime: string | undefined;
};

type Candidate = {
  value: string;
  mime: string | undefined;
};

const DROP = Symbol("drop-image");
const DROPPED_IMAGE_TEXT = "[image unavailable: offload failed]";

async function readConfig(): Promise<OffloadConfig | null> {
  let endpoint: string;
  try {
    endpoint = await resolveEphemeralUrl();
  } catch {
    return null;
  }

  const minCharsRaw = Number.parseInt(
    process.env.EPHEMERAL_OFFLOAD_MIN_CHARS ?? "",
    10,
  );
  const minChars =
    Number.isFinite(minCharsRaw) && minCharsRaw > 0 ? minCharsRaw : 0;

  const timeoutRaw = Number.parseFloat(
    process.env.EPHEMERAL_TIMEOUT_SECONDS ?? "",
  );
  const timeoutMs =
    Number.isFinite(timeoutRaw) && timeoutRaw > 0
      ? Math.round(timeoutRaw * 1000)
      : 30000;

  return { endpoint, minChars, timeoutMs };
}

function asString(value: unknown): string | undefined {
  return typeof value === "string" && value.length > 0 ? value : undefined;
}

function mimeFromDataUrl(value: string): string | undefined {
  const match = /^data:([^;,]+)[;,]/.exec(value);
  return match && match[1] ? match[1] : undefined;
}

function isPlainObject(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function imageRefFromNode(node: Record<string, unknown>): ImageRef | null {
  const keys: ("data" | "image")[] = ["data", "image"];
  const typeStr = asString(node.type);
  const declaredMime = asString(node.mediaType) ?? asString(node.mimeType);

  for (const key of keys) {
    const value = node[key];
    if (typeof value !== "string" || value.length === 0) continue;
    if (value.startsWith("http://") || value.startsWith("https://")) continue;

    const mime = value.startsWith("data:")
      ? mimeFromDataUrl(value)
      : declaredMime;

    const looksImage =
      (typeof mime === "string" && mime.startsWith("image/")) ||
      typeStr === "image" ||
      typeStr === "image-data";

    if (looksImage) {
      return { key, value, mime: mime ?? declaredMime };
    }
  }

  return null;
}

function collect(
  node: unknown,
  minChars: number,
  out: Map<string, Candidate>,
): void {
  if (Array.isArray(node)) {
    for (const item of node) collect(item, minChars, out);
    return;
  }
  if (!isPlainObject(node)) return;

  const ref = imageRefFromNode(node);
  if (ref) {
    if (ref.value.length >= minChars && !out.has(ref.value)) {
      out.set(ref.value, { value: ref.value, mime: ref.mime });
    }
    return;
  }

  for (const value of Object.values(node)) collect(value, minChars, out);
}

async function offloadOne(
  candidate: Candidate,
  config: OffloadConfig,
  serviceToken: string,
  accessToken: string,
): Promise<string | null> {
  const body = candidate.value.startsWith("data:")
    ? { data_url: candidate.value }
    : {
        data: candidate.value,
        content_type: candidate.mime ?? "application/octet-stream",
      };

  const headers: Record<string, string> = {
    "content-type": "application/json",
    authorization: `Bearer ${serviceToken}`,
    [EPHEMERAL_USER_TOKEN_HEADER]: accessToken,
  };

  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), config.timeoutMs);

  try {
    const response = await fetch(`${config.endpoint}/offload`, {
      method: "POST",
      headers,
      body: JSON.stringify(body),
      cache: "no-store",
      signal: controller.signal,
    });
    if (!response.ok) return null;
    const parsed = (await response.json()) as { url?: unknown };
    return typeof parsed.url === "string" && parsed.url.length > 0
      ? parsed.url
      : null;
  } catch {
    return null;
  } finally {
    clearTimeout(timer);
  }
}

function transform(
  node: unknown,
  resolved: Map<string, string | null>,
): unknown | typeof DROP {
  if (Array.isArray(node)) {
    const next: unknown[] = [];
    for (const item of node) {
      const result = transform(item, resolved);
      if (result === DROP) continue;
      next.push(result);
    }
    return next;
  }

  if (!isPlainObject(node)) return node;

  const ref = imageRefFromNode(node);
  if (ref && resolved.has(ref.value)) {
    const url = resolved.get(ref.value);
    if (!url) return DROP;
    return { ...node, [ref.key]: url };
  }

  const next: Record<string, unknown> = {};
  for (const [key, value] of Object.entries(node)) {
    const result = transform(value, resolved);
    if (result === DROP) continue;
    next[key] = result;
  }
  return next;
}

function ensureNonEmptyContentArrays(node: unknown): unknown {
  if (Array.isArray(node)) {
    return node.map(ensureNonEmptyContentArrays);
  }
  if (!isPlainObject(node)) return node;

  const next: Record<string, unknown> = {};
  for (const [key, value] of Object.entries(node)) {
    if (
      key === "content" &&
      Array.isArray(value) &&
      value.length === 0 &&
      isPlainObject(node) &&
      asString(node.type) === undefined
    ) {
      next[key] = [{ type: "text", text: DROPPED_IMAGE_TEXT }];
      continue;
    }
    if (
      key === "value" &&
      Array.isArray(value) &&
      value.length === 0 &&
      asString(node.type) === "content"
    ) {
      next[key] = [{ type: "text", text: DROPPED_IMAGE_TEXT }];
      continue;
    }
    next[key] = ensureNonEmptyContentArrays(value);
  }
  return next;
}

export async function offloadImagesInMessages(
  messages: ModelMessage[],
  auth: EphemeralAuth,
): Promise<ModelMessage[]> {
  const config = await readConfig();
  if (!config) return messages;

  const candidates = new Map<string, Candidate>();
  for (const message of messages) {
    const content = (message as { content?: unknown }).content;
    if (Array.isArray(content)) collect(content, config.minChars, candidates);
  }
  if (candidates.size === 0) return messages;

  let serviceToken: string;
  try {
    serviceToken = await mintEphemeralServiceToken(auth.sub);
  } catch {
    return messages;
  }

  const list = [...candidates.values()];
  const results = await Promise.all(
    list.map((c) => offloadOne(c, config, serviceToken, auth.accessToken)),
  );

  const resolved = new Map<string, string | null>();
  list.forEach((candidate, index) => {
    resolved.set(candidate.value, results[index]);
  });

  const rewritten: ModelMessage[] = [];
  for (const message of messages) {
    const content = (message as { content?: unknown }).content;
    if (!Array.isArray(content)) {
      rewritten.push(message);
      continue;
    }

    const transformed = transform(content, resolved) as unknown[];
    if (transformed.length === 0) continue;

    const cleaned = ensureNonEmptyContentArrays(transformed) as unknown[];
    rewritten.push({ ...message, content: cleaned } as ModelMessage);
  }

  return rewritten;
}
