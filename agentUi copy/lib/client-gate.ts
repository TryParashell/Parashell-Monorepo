const CLIENT_PREFIX = "PS-ELoader/"

export function isAcceptedUserAgent(userAgent: string | null | undefined): boolean {
  if (typeof userAgent !== "string") return false
  const trimmed = userAgent.trim()
  if (!trimmed.startsWith(CLIENT_PREFIX)) return false
  const version = trimmed.slice(CLIENT_PREFIX.length)
  return version.length > 0
}
