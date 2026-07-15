import type { APIEvent } from "@solidjs/start";
import type { DownloadPlatform } from "../types";

const assetNames: Record<string, string> = {
  "darwin-aarch64-dmg": "parashell-desktop-mac-arm64.dmg",
  "darwin-x64-dmg": "parashell-desktop-mac-x64.dmg",
  "windows-x64-nsis": "parashell-desktop-win-x64.exe",
  "linux-x64-deb": "parashell-desktop-linux-amd64.deb",
  "linux-x64-appimage": "parashell-desktop-linux-x86_64.AppImage",
  "linux-x64-rpm": "parashell-desktop-linux-x86_64.rpm",
} satisfies Record<DownloadPlatform, string>;

const downloadNames: Record<string, string> = {
  "darwin-aarch64-dmg": "Parashell Desktop.dmg",
  "darwin-x64-dmg": "Parashell Desktop.dmg",
  "windows-x64-nsis": "Parashell Desktop Installer.exe",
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
