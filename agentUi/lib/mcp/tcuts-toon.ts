import { encodeToon } from "../toon/encode";
import { decodeToon } from "../toon/decode";

import { collapseEmbeddedJson, stripJsonFence } from "./minify-json";

export type TcutsDirection = "input" | "output";

const TOON_FENCE_RE = /^```([A-Za-z0-9_-]*)[ \t]*\r?\n([\s\S]*?)\r?\n?```$/;
const TOON_HEADER_RE = /(?:^|\n)[^\n:]*\[\d+(?:[|\t])?\](?:\{[^\n}]*\})?:/;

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

function extractToonFence(value: string): string | null {
  const trimmed = value.trim();
  if (!trimmed.startsWith("```")) {
    return null;
  }
  const match = TOON_FENCE_RE.exec(trimmed);
  if (!match || match[1].toLowerCase() !== "toon") {
    return null;
  }
  return match[2];
}

function decodeToonString(value: string): unknown {
  const fenced = extractToonFence(value);
  if (fenced !== null) {
    try {
      return decodeToon(fenced);
    } catch {
      return value;
    }
  }
  if (TOON_HEADER_RE.test(value)) {
    try {
      const decoded = decodeToon(value);
      if (decoded !== null && typeof decoded === "object") {
        return decoded;
      }
    } catch {
      return value;
    }
  }
  return value;
}

function decodeToonContainer(value: unknown): unknown {
  if (typeof value === "string") {
    return decodeToonString(value);
  }
  if (Array.isArray(value)) {
    return value.map((item) => decodeToonContainer(item));
  }
  if (isPlainObject(value)) {
    const result: Record<string, unknown> = {};
    for (const [key, item] of Object.entries(value)) {
      result[key] = decodeToonContainer(item);
    }
    return result;
  }
  return value;
}

export function tcutsToon(payload: string, direction: "output"): string;
export function tcutsToon(
  payload: Record<string, unknown>,
  direction: "input",
): Record<string, unknown>;
export function tcutsToon(
  payload: string | Record<string, unknown>,
  direction: TcutsDirection,
): string | Record<string, unknown> {
  if (direction === "output") {
    return encodeToonOutput(payload as string);
  }
  return decodeToonContainer(payload) as Record<string, unknown>;
}

export function tcutsToonPayload(payload: unknown): string {
  if (typeof payload === "string") {
    return tcutsToon(payload, "output");
  }
  return tcutsToon(JSON.stringify(payload ?? null), "output");
}
