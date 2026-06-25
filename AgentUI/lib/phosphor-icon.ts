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

function resolveFromRegistry(source: IconRegistry, name: string): Icon | null {
  if (!name || typeof name !== "string") return null;

  const normalized = normalizeIconName(name);
  if (normalized.length === 0) return null;

  const direct = source[normalized];
  if (isRenderableIcon(direct)) return direct;

  const withoutSuffix = toPascalCase(name);
  const legacy = source[withoutSuffix];
  if (isRenderableIcon(legacy)) return legacy;

  return null;
}

function loadRegistry(): Promise<IconRegistry> {
  if (registry) return Promise.resolve(registry);
  if (registryPromise) return registryPromise;

  registryPromise = import("@/lib/phosphor-icon-registry").then((mod) => {
    registry = mod.iconRegistry;
    return registry;
  });
  return registryPromise;
}

export function getCachedPhosphorIcon(name: string): Icon | null {
  if (!registry) return null;
  return resolveFromRegistry(registry, name);
}

export function loadPhosphorIcon(name: string): Promise<Icon | null> {
  return loadRegistry().then((source) => resolveFromRegistry(source, name));
}
