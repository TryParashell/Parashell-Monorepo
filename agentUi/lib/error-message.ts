type UnknownRecord = Record<string, unknown>;

function isRecord(value: unknown): value is UnknownRecord {
  return typeof value === "object" && value !== null;
}

function extractJsonChunks(value: string): unknown[] {
  const results: unknown[] = [];
  for (let i = 0; i < value.length; i += 1) {
    const open = value[i];
    if (open !== "{" && open !== "[") {
      continue;
    }
    const close = open === "{" ? "}" : "]";
    let depth = 0;
    let inString = false;
    let escaped = false;
    for (let j = i; j < value.length; j += 1) {
      const char = value[j];
      if (inString) {
        if (escaped) {
          escaped = false;
        } else if (char === "\\") {
          escaped = true;
        } else if (char === '"') {
          inString = false;
        }
        continue;
      }
      if (char === '"') {
        inString = true;
        continue;
      }
      if (char === open) {
        depth += 1;
      } else if (char === close) {
        depth -= 1;
        if (depth === 0) {
          const candidate = value.slice(i, j + 1);
          try {
            results.push(JSON.parse(candidate));
          } catch {
            void candidate;
          }
          i = j;
          break;
        }
      }
    }
  }
  return results;
}

function collectMessages(value: unknown, depth: number, out: string[]): void {
  if (depth > 12) {
    return;
  }

  if (typeof value === "string") {
    const chunks = extractJsonChunks(value);
    for (const chunk of chunks) {
      collectMessages(chunk, depth + 1, out);
    }
    return;
  }

  if (Array.isArray(value)) {
    for (const item of value) {
      collectMessages(item, depth + 1, out);
    }
    return;
  }

  if (isRecord(value)) {
    for (const [key, child] of Object.entries(value)) {
      if (key === "message" && typeof child === "string") {
        const chunks = extractJsonChunks(child);
        if (chunks.length > 0) {
          for (const chunk of chunks) {
            collectMessages(chunk, depth + 1, out);
          }
        }
        out.push(child);
        continue;
      }
      collectMessages(child, depth + 1, out);
    }
  }
}

const PREFIX_NOISE = /^(litellm\.\w+:\s*|\w+(?:Exception|Error)\s*-\s*)/i;

function scoreMessage(message: string): number {
  let score = message.length;
  if (PREFIX_NOISE.test(message)) {
    score -= 1000;
  }
  if (/Received Model Group|Model Group Fallbacks|user_id/i.test(message)) {
    score -= 1000;
  }
  if (/^\{|^\[/.test(message.trim())) {
    score -= 2000;
  }
  if (/Provider returned error/i.test(message)) {
    score -= 500;
  }
  return score;
}

function cleanMessage(message: string): string {
  return message.replace(PREFIX_NOISE, "").trim();
}

export function extractReadableError(error: unknown): string {
  const candidates: string[] = [];

  if (isRecord(error)) {
    const responseBody = error.responseBody;
    if (typeof responseBody === "string") {
      collectMessages(responseBody, 0, candidates);
    }

    const data = error.data;
    if (data !== undefined) {
      collectMessages(data, 0, candidates);
    }

    const cause = error.cause;
    if (cause !== undefined) {
      collectMessages(cause, 0, candidates);
    }

    if (typeof error.message === "string") {
      collectMessages(error.message, 0, candidates);
    }
  } else if (typeof error === "string") {
    collectMessages(error, 0, candidates);
  }

  const cleaned = candidates.reduce<string[]>((acc, message) => {
    const trimmed = cleanMessage(message);
    if (trimmed.length > 0) {
      acc.push(trimmed);
    }
    return acc;
  }, []);

  if (cleaned.length === 0) {
    if (isRecord(error) && typeof error.message === "string") {
      return cleanMessage(error.message);
    }
    if (error instanceof Error) {
      return error.message;
    }
    return "An unexpected error occurred while generating the response.";
  }

  cleaned.sort((a, b) => scoreMessage(b) - scoreMessage(a));
  return cleaned[0];
}
