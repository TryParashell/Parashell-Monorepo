const FENCE_LANG_RE = /^```[A-Za-z0-9_-]*[ \t]*/;

export function stripJsonFence(text: string): string {
  const stripped = text.trim();
  if (
    stripped.length < 6 ||
    !stripped.startsWith("```") ||
    !stripped.endsWith("```")
  ) {
    return stripped;
  }
  const body = stripped.slice(0, -3).replace(FENCE_LANG_RE, "");
  return body.trim();
}

export function collapseEmbeddedJson(value: unknown): unknown {
  if (typeof value === "string") {
    const candidate = stripJsonFence(value);
    const first = candidate.charAt(0);
    if (first === "{" || first === "[") {
      let parsed: unknown;
      try {
        parsed = JSON.parse(candidate);
      } catch {
        return value;
      }
      if (parsed !== null && typeof parsed === "object") {
        return collapseEmbeddedJson(parsed);
      }
    }
    return value;
  }
  if (Array.isArray(value)) {
    return value.map((item) => collapseEmbeddedJson(item));
  }
  if (value !== null && typeof value === "object") {
    const result: Record<string, unknown> = {};
    for (const [key, item] of Object.entries(
      value as Record<string, unknown>,
    )) {
      result[key] = collapseEmbeddedJson(item);
    }
    return result;
  }
  return value;
}

export function compactJsonValue(value: unknown): string {
  return JSON.stringify(collapseEmbeddedJson(value) ?? null);
}

export function minifyJsonText(text: string): string {
  if (typeof text !== "string" || text.trim().length === 0) {
    return text;
  }
  const candidate = stripJsonFence(text);
  const first = candidate.charAt(0);
  if (first !== "{" && first !== "[") {
    return text;
  }
  let parsed: unknown;
  try {
    parsed = JSON.parse(candidate);
  } catch {
    return text;
  }
  return compactJsonValue(parsed);
}
