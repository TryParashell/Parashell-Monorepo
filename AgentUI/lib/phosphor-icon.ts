import * as PhosphorIcons from "@phosphor-icons/react"
import type { Icon } from "@phosphor-icons/react"

const iconRegistry = PhosphorIcons as unknown as Record<string, Icon>

function toPascalCase(value: string): string {
  return value
    .replace(/[^a-zA-Z0-9]+/g, " ")
    .trim()
    .split(/\s+/)
    .map((word) => word.charAt(0).toUpperCase() + word.slice(1).toLowerCase())
    .join("")
}

export function normalizeIconName(name: string): string {
  const pascal = toPascalCase(name)
  if (pascal.length === 0) return ""
  if (pascal.endsWith("Icon")) return pascal
  return `${pascal}Icon`
}

export function resolvePhosphorIcon(name: string): Icon | null {
  if (!name || typeof name !== "string") return null

  const normalized = normalizeIconName(name)
  if (normalized.length === 0) return null

  const direct = iconRegistry[normalized]
  if (typeof direct === "function" || typeof direct === "object") {
    return direct as Icon
  }

  const withoutSuffix = toPascalCase(name)
  const legacy = iconRegistry[withoutSuffix]
  if (typeof legacy === "function" || typeof legacy === "object") {
    return legacy as Icon
  }

  return null
}

export function isValidPhosphorIcon(name: string): boolean {
  return resolvePhosphorIcon(name) !== null
}
