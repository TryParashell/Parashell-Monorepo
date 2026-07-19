import { encodeToon } from "../toon/encode";
import { collapseEmbeddedJson, stripJsonFence } from "./minify-json";

function isPlainObject(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function encodeToonOutput(text: string): string {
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
  const collapsed = collapseEmbeddedJson(parsed);
  return encodeToon(collapsed);
}

function stripWhitespaceOnlyStrings(value: unknown): unknown {
  if (typeof value === "string") {
    return /^\s{2,}$/.test(value) ? "" : value;
  }
  if (Array.isArray(value)) {
    return value.map((item) => stripWhitespaceOnlyStrings(item));
  }
  if (isPlainObject(value)) {
    return Object.fromEntries(
      Object.entries(value).map(([key, item]) => [
        key,
        stripWhitespaceOnlyStrings(item),
      ]),
    );
  }
  return value;
}

export function tcutsToon(responseText: string): string {
  return encodeToonOutput(responseText);
}

export function tcutsToonResponse(response: unknown): string {
  if (typeof response === "string") {
    return tcutsToon(response);
  }
  return tcutsToon(JSON.stringify(stripWhitespaceOnlyStrings(response ?? null)));
}
