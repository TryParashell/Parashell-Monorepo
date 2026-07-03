import type { ComponentType } from "react";
import { WindowsIcon } from "@/components/icons/windows-icon";
import { AppleIcon } from "@/components/icons/apple-icon";
import { LinuxIcon } from "@/components/icons/linux-icon";
import type { ArchId, PlatformId } from "@/hooks/use-platform";

export interface DownloadTarget {
  id: string;
  archLabel: string;
  arch: ArchId;
}

export interface PlatformConfig {
  id: PlatformId;
  name: string;
  icon: ComponentType<{ className?: string }>;
  targets: DownloadTarget[];
}

export const SUPPORTED_PLATFORMS: PlatformConfig[] = [
  {
    id: "windows",
    name: "Windows",
    icon: WindowsIcon,
    targets: [{ id: "win-64", archLabel: "x86-64", arch: "x64" }],
  },
  {
    id: "mac",
    name: "macOS",
    icon: AppleIcon,
    targets: [{ id: "osx-arm64", archLabel: "Apple Silicon", arch: "arm64" }],
  },
  {
    id: "linux",
    name: "Linux",
    icon: LinuxIcon,
    targets: [
      { id: "linux-64", archLabel: "x86-64", arch: "x64" },
      { id: "linux-aarch64", archLabel: "ARM64", arch: "arm64" },
    ],
  },
];

export function getPlatformConfig(id: PlatformId): PlatformConfig | undefined {
  return SUPPORTED_PLATFORMS.find((platform) => platform.id === id);
}

export function getRecommendedTargetId(
  config: PlatformConfig,
  arch: ArchId,
): string {
  const match = config.targets.find((target) => target.arch === arch);
  return (match ?? config.targets[0]).id;
}
