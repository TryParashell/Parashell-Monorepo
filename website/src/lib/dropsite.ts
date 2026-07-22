import type { DownloadPlatform } from "~/routes/download/types";

export interface DropsiteAsset {
  name: string;
  download_url: string;
  size: number | null;
  content_type: string | null;
}

export interface DropsiteRelease {
  version: string;
  major: number;
  minor: number;
  patch: number;
  prerelease: boolean;
  tag: string;
  name: string;
  notes: string;
  published_at: string | null;
  html_url: string;
  download_url: string;
  asset_name: string | null;
  asset_size: number | null;
  assets: DropsiteAsset[];
}

export interface ResolvedRelease {
  version: string;
  tag: string;
  htmlUrl: string;
  publishedAt: string | null;
  downloads: Record<DownloadPlatform, string | null>;
}

const PLATFORMS: DownloadPlatform[] = [
  "darwin-aarch64",
  "windows-x64",
  "linux-x64",
  "linux-aarch64",
];

interface PlatformRule {
  extensions: string[];
  os: string[];
  arch: string[];
  excludeArch: string[];
}

const PLATFORM_RULES: Record<DownloadPlatform, PlatformRule> = {
  "windows-x64": {
    extensions: [".exe", ".msi"],
    os: ["win", "windows"],
    arch: ["x64", "x86_64", "amd64"],
    excludeArch: ["arm64", "aarch64"],
  },
  "darwin-aarch64": {
    extensions: [".dmg", ".pkg"],
    os: ["mac", "darwin", "osx"],
    arch: ["arm64", "aarch64"],
    excludeArch: [],
  },
  "linux-x64": {
    extensions: [".appimage", ".deb", ".rpm"],
    os: ["linux"],
    arch: ["x64", "x86_64", "amd64"],
    excludeArch: ["arm64", "aarch64"],
  },
  "linux-aarch64": {
    extensions: [".appimage", ".rpm", ".deb"],
    os: ["linux"],
    arch: ["arm64", "aarch64"],
    excludeArch: ["x86_64", "amd64", "x64"],
  },
};

const DEFAULT_DROPSITE_URL = "https://api8.parashell.cloud";
const LATEST_PATH = "/latest";
const CACHE_TTL_MS = 300_000;
const FETCH_TIMEOUT_MS = 10_000;

let cached: { release: DropsiteRelease; expiresAt: number } | null = null;

function dropsiteBase(): string {
  const configured = process.env.DROPSITE_URL?.trim();
  return (
    configured && configured.length > 0 ? configured : DEFAULT_DROPSITE_URL
  ).replace(/\/$/, "");
}

export async function fetchLatestRelease(): Promise<DropsiteRelease | null> {
  const now = Date.now();
  if (cached && now < cached.expiresAt) return cached.release;

  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), FETCH_TIMEOUT_MS);
  try {
    const response = await fetch(`${dropsiteBase()}${LATEST_PATH}`, {
      headers: { Accept: "application/json" },
      signal: controller.signal,
    });
    if (!response.ok) return null;
    const release = (await response.json()) as DropsiteRelease;
    if (
      typeof release?.version !== "string" ||
      !Array.isArray(release.assets)
    ) {
      return null;
    }
    cached = { release, expiresAt: now + CACHE_TTL_MS };
    return release;
  } catch (error) {
    console.error("Failed to reach Dropsite:", error);
    return null;
  } finally {
    clearTimeout(timer);
  }
}

function minMacOsVersion(name: string): number {
  const match = name.match(/macos(\d+)/);
  return match ? Number.parseInt(match[1], 10) : Number.POSITIVE_INFINITY;
}

export function assetUrlForPlatform(
  release: DropsiteRelease,
  platform: DownloadPlatform,
): string | null {
  const rule = PLATFORM_RULES[platform];
  let best: { url: string; score: number; minOs: number } | null = null;

  for (const asset of release.assets) {
    const name = asset.name.toLowerCase();
    if (!rule.extensions.some((ext) => name.endsWith(ext))) continue;
    if (rule.excludeArch.some((token) => name.includes(token))) continue;

    let score = 0;
    if (rule.arch.some((token) => name.includes(token))) score += 2;
    if (rule.os.some((token) => name.includes(token))) score += 1;

    const minOs = minMacOsVersion(name);
    const better =
      !best ||
      score > best.score ||
      (score === best.score && minOs < best.minOs);
    if (better) {
      best = { url: asset.download_url, score, minOs };
    }
  }

  return best?.url ?? null;
}

export function resolveRelease(release: DropsiteRelease): ResolvedRelease {
  const downloads = {} as Record<DownloadPlatform, string | null>;
  for (const platform of PLATFORMS) {
    downloads[platform] = assetUrlForPlatform(release, platform);
  }
  return {
    version: release.version,
    tag: release.tag,
    htmlUrl: release.html_url,
    publishedAt: release.published_at,
    downloads,
  };
}
