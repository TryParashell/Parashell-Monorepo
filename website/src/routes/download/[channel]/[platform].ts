import type { APIEvent } from "@solidjs/start/server";
import type { DownloadPlatform } from "../types";
import { assetUrlForPlatform, fetchLatestRelease } from "~/lib/dropsite";

const KNOWN_PLATFORMS: ReadonlySet<string> = new Set<DownloadPlatform>([
  "darwin-aarch64",
  "windows-x64",
  "linux-x64",
  "linux-aarch64",
]);

const GITHUB_RELEASES_LATEST =
  "https://github.com/TryParashell/Parashell/releases/latest";

export async function GET({ params: { platform } }: APIEvent) {
  if (!KNOWN_PLATFORMS.has(platform)) {
    return new Response(null, { status: 404 });
  }

  const release = await fetchLatestRelease();
  if (!release) {
    return Response.redirect(GITHUB_RELEASES_LATEST, 302);
  }

  const assetUrl = assetUrlForPlatform(release, platform as DownloadPlatform);
  return Response.redirect(assetUrl ?? release.html_url, 302);
}
