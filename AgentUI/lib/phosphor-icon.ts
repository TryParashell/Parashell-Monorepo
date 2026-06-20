import type { Icon } from "@phosphor-icons/react";

const FORWARD_REF_TYPE = Symbol.for("react.forward_ref");
const MEMO_TYPE = Symbol.for("react.memo");

export const DEFAULT_ICON_NAME = "Chat";

type IconRegistry = Record<string, Icon>;

let registry: IconRegistry | null = null;
let registryPromise: Promise<IconRegistry> | null = null;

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

export function loadPhosphorRegistry(): Promise<IconRegistry> {
  if (registry) return Promise.resolve(registry);
  if (!registryPromise) {
    registryPromise = import("@phosphor-icons/react")
      .then((mod) => {
        registry = mod as unknown as IconRegistry;
        return registry;
      })
      .catch((error) => {
        registryPromise = null;
        throw error;
      });
  }
  return registryPromise;
}

function resolveFrom(source: IconRegistry, name: string): Icon | null {
  const normalized = normalizeIconName(name);
  if (normalized.length === 0) return null;

  const direct = source[normalized];
  if (isRenderableIcon(direct)) return direct;

  const legacy = source[toPascalCase(name)];
  if (isRenderableIcon(legacy)) return legacy;

  return null;
}

export function getResolvedPhosphorIcon(name: string): Icon | null {
  if (!name || typeof name !== "string" || !registry) return null;
  return resolveFrom(registry, name);
}

export async function resolvePhosphorIconAsync(
  name: string,
): Promise<Icon | null> {
  if (!name || typeof name !== "string") return null;
  const source = await loadPhosphorRegistry();
  return resolveFrom(source, name);
}
