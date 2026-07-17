export function resolveRedirectUri(
  _explicitRedirectUri: string | undefined,
  _appUrl: string | undefined,
): string {
  return "https://dash.parashell.cloud/callback";
}
