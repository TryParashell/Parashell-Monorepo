import type { APIEvent } from "@solidjs/start/server";
import type { DownloadPlatform } from "../types";
import { assetUrlForPlatform, fetchLatestRelease } from "~/lib/dropsite";

const assetNames: Record<string, string> = {
  "darwin-aarch64": "parashell-desktop-mac-arm64.dmg",
  "windows-x64": "parashell-desktop-win-x64.exe",
  "linux-x64": "parashell-desktop-linux-x86_64.AppImage",
  "linux-aarch64": "parashell-desktop-linux-aarch64.AppImage",
} satisfies Record<DownloadPlatform, string>;

const downloadNames: Record<string, string> = {
  "darwin-aarch64": "Parashell Desktop.dmg",
  "windows-x64": "Parashell Desktop Installer.exe",
} satisfies { [K in DownloadPlatform]?: string };

function releaseBase(channel: string) {
  const base =
    process.env.PARASHELL_RELEASE_BASE ??
    "https://www.parashell.cloud/releases";
  return `${base.replace(/\/$/, "")}/${channel === "stable" ? "stable" : "beta"}/latest`;
}

export async function GET({ params: { platform, channel } }: APIEvent) {
  const assetName = assetNames[platform];
  if (!assetName) return new Response(null, { status: 404 });

  if (channel === "stable") {
    const release = await fetchLatestRelease();
    if (release) {
      const assetUrl = assetUrlForPlatform(
        release,
        platform as DownloadPlatform,
      );
      if (assetUrl) {
        return Response.redirect(assetUrl, 302);
      }
    }
  }

  const resp = await fetch(`${releaseBase(channel)}/${assetName}`);

  const downloadName = downloadNames[platform];
  const headers = new Headers(resp.headers);
  if (downloadName)
    headers.set(
      "content-disposition",
      `attachment; filename="${downloadName}"`,
    );

  return new Response(resp.body, {
    status: resp.status,
    statusText: resp.statusText,
    headers,
  });
}
