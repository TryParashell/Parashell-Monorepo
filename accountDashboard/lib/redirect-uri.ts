function ensureScheme(value: string): string {
  return /^[a-zA-Z][a-zA-Z\d+\-.]*:\/\//.test(value)
    ? value
    : `https://${value}`;
}

function stripTrailingSlashes(value: string): string {
  return value.replace(/\/+$/, "");
}

export function resolveRedirectUri(
  explicitRedirectUri: string | undefined,
  appUrl: string | undefined,
): string {
  const source = (explicitRedirectUri ?? "").trim() || (appUrl ?? "").trim();
  if (!source) {
    return "";
  }

  const withScheme = ensureScheme(source);

  let base: URL;
  try {
    base = new URL(withScheme);
  } catch {
    console.error(
      "[redirect-uri] Ignoring malformed redirect URI / APP_URL value",
    );
    return "";
  }

  const path = stripTrailingSlashes(base.pathname);
  base.pathname = path.endsWith("/callback") ? path : `${path}/callback`;

  return base.toString();
}
