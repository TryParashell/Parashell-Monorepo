import * as PhosphorIcons from "@phosphor-icons/react";
import type { Icon } from "@phosphor-icons/react";

const iconRegistry = PhosphorIcons as unknown as Record<string, Icon>;

const FORWARD_REF_TYPE = Symbol.for("react.forward_ref");
const MEMO_TYPE = Symbol.for("react.memo");

export const DEFAULT_ICON_NAME = "Chat";

function isRenderableIcon(value: unknown): value is Icon {
  if (typeof value === "function") return true;
  if (typeof value === "object" && value !== null) {
    const marker = (value as { $$typeof?: symbol }).$$typeof;
    return marker === FORWARD_REF_TYPE || marker === MEMO_TYPE;
  }
  return false;
}

function toPascalCase(value: string): string {
  return value
    .replace(/[^a-zA-Z0-9]+/g, " ")
    .trim()
    .split(/\s+/)
    .map((word) => word.charAt(0).toUpperCase() + word.slice(1).toLowerCase())
    .join("");
}

export function normalizeIconName(name: string): string {
  const pascal = toPascalCase(name);
  if (pascal.length === 0) return "";
  if (pascal.endsWith("Icon")) return pascal;
  return `${pascal}Icon`;
}

export function resolvePhosphorIcon(name: string): Icon | null {
  if (!name || typeof name !== "string") return null;

  const normalized = normalizeIconName(name);
  if (normalized.length === 0) return null;

  const direct = iconRegistry[normalized];
  if (isRenderableIcon(direct)) return direct;

  const withoutSuffix = toPascalCase(name);
  const legacy = iconRegistry[withoutSuffix];
  if (isRenderableIcon(legacy)) return legacy;

  return null;
}

export function isValidPhosphorIcon(name: string): boolean {
  return resolvePhosphorIcon(name) !== null;
}
