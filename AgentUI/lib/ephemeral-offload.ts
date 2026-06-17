import type { ModelMessage } from "ai";

type OffloadConfig = {
  endpoint: string;
  minChars: number;
  timeoutMs: number;
  token: string | undefined;
};

type Candidate = {
  value: string;
  mediaType: string | undefined;
};

type MutablePart = {
  type: string;
  data?: unknown;
  image?: unknown;
  mediaType?: unknown;
  output?: unknown;
  [key: string]: unknown;
};

function readConfig(): OffloadConfig | null {
  const endpoint = (process.env.EPHEMERAL_URL ?? "").trim().replace(/\/+$/, "");
  if (!endpoint) return null;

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

  const token = process.env.EPHEMERAL_TOKEN?.trim() || undefined;

  return { endpoint, minChars, timeoutMs, token };
}

function mimeFromDataUrl(value: string): string | undefined {
  const match = /^data:([^;,]+)[;,]/.exec(value);
  return match ? match[1] : undefined;
}

function isOffloadableImage(
  value: unknown,
  mediaType: unknown,
): value is string {
  if (typeof value !== "string" || value.length === 0) return false;
  if (value.startsWith("http://") || value.startsWith("https://")) return false;

  const mime = value.startsWith("data:")
    ? mimeFromDataUrl(value)
    : typeof mediaType === "string"
      ? mediaType
      : undefined;

  return typeof mime === "string" && mime.startsWith("image/");
}

function collectFromParts(
  parts: MutablePart[],
  out: Map<string, Candidate>,
): void {
  for (const part of parts) {
    if (part.type === "file" && isOffloadableImage(part.data, part.mediaType)) {
      const value = part.data as string;
      if (!out.has(value)) {
        out.set(value, {
          value,
          mediaType:
            typeof part.mediaType === "string" ? part.mediaType : undefined,
        });
      }
      continue;
    }

    if (
      part.type === "image" &&
      isOffloadableImage(part.image, part.mediaType)
    ) {
      const value = part.image as string;
      if (!out.has(value)) {
        out.set(value, {
          value,
          mediaType:
            typeof part.mediaType === "string" ? part.mediaType : undefined,
        });
      }
      continue;
    }

    if (part.type === "tool-result") {
      const output = part.output as
        | { type?: unknown; value?: unknown }
        | undefined;
      if (output && output.type === "content" && Array.isArray(output.value)) {
        for (const item of output.value as MutablePart[]) {
          if (isOffloadableImage(item.data, item.mediaType)) {
            const value = item.data as string;
            if (!out.has(value)) {
              out.set(value, {
                value,
                mediaType:
                  typeof item.mediaType === "string"
                    ? item.mediaType
                    : undefined,
              });
            }
          }
        }
      }
    }
  }
}

function collectCandidates(
  messages: ModelMessage[],
  minChars: number,
): Map<string, Candidate> {
  const candidates = new Map<string, Candidate>();
  for (const message of messages) {
    const content = (message as { content?: unknown }).content;
    if (!Array.isArray(content)) continue;
    collectFromParts(content as MutablePart[], candidates);
  }

  for (const [key, candidate] of candidates) {
    if (candidate.value.length < minChars) candidates.delete(key);
  }

  return candidates;
}

async function offloadOne(
  candidate: Candidate,
  config: OffloadConfig,
): Promise<string | null> {
  const body = candidate.value.startsWith("data:")
    ? { data_url: candidate.value }
    : {
        data: candidate.value,
        content_type: candidate.mediaType ?? "application/octet-stream",
      };

  const headers: Record<string, string> = {
    "content-type": "application/json",
  };
  if (config.token) headers["authorization"] = `Bearer ${config.token}`;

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

const DROPPED_IMAGE_TEXT = "[image unavailable: offload failed]";

function rewriteParts(
  parts: MutablePart[],
  resolved: Map<string, string | null>,
): MutablePart[] {
  const rewritten: MutablePart[] = [];

  for (const part of parts) {
    if (part.type === "file" && typeof part.data === "string") {
      if (resolved.has(part.data)) {
        const url = resolved.get(part.data);
        if (url) rewritten.push({ ...part, data: url });
        continue;
      }
    }

    if (part.type === "image" && typeof part.image === "string") {
      if (resolved.has(part.image)) {
        const url = resolved.get(part.image);
        if (url) rewritten.push({ ...part, image: url });
        continue;
      }
    }

    if (part.type === "tool-result") {
      const output = part.output as
        | { type?: unknown; value?: unknown }
        | undefined;
      if (output && output.type === "content" && Array.isArray(output.value)) {
        const value: MutablePart[] = [];
        for (const item of output.value as MutablePart[]) {
          if (typeof item.data === "string" && resolved.has(item.data)) {
            const url = resolved.get(item.data);
            if (url) value.push({ ...item, data: url });
            continue;
          }
          value.push(item);
        }
        if (value.length === 0) {
          value.push({ type: "text", text: DROPPED_IMAGE_TEXT });
        }
        rewritten.push({ ...part, output: { ...output, value } });
        continue;
      }
    }

    rewritten.push(part);
  }

  return rewritten;
}

export async function offloadImagesInMessages(
  messages: ModelMessage[],
): Promise<ModelMessage[]> {
  const config = readConfig();
  if (!config) return messages;

  const candidates = collectCandidates(messages, config.minChars);
  if (candidates.size === 0) return messages;

  const list = [...candidates.values()];
  const results = await Promise.all(list.map((c) => offloadOne(c, config)));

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
    const newContent = rewriteParts(content as MutablePart[], resolved);
    if (newContent.length === 0) continue;
    rewritten.push({ ...message, content: newContent } as ModelMessage);
  }

  return rewritten;
}
