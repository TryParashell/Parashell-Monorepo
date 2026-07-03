"use client";

import { useEffect, useState } from "react";
import { UAParser } from "ua-parser-js";

export type PlatformId = "windows" | "mac" | "linux" | "other";
export type ArchId = "x64" | "arm64" | "other";

export interface PlatformInfo {
  platform: PlatformId;
  arch: ArchId;
}

const LINUX_OS = new Set([
  "Linux",
  "Arch",
  "CentOS",
  "Debian",
  "Deepin",
  "elementary OS",
  "Fedora",
  "Gentoo",
  "GNU",
  "Knoppix",
  "Kubuntu",
  "Linpus",
  "Linspire",
  "Mageia",
  "Mandriva",
  "Manjaro",
  "Mint",
  "PCLinuxOS",
  "Raspbian",
  "RedHat",
  "Sabayon",
  "Slackware",
  "SUSE",
  "Ubuntu",
  "VectorLinux",
  "Xubuntu",
  "Zenwalk",
]);

function normalizePlatform(osName: string | undefined): PlatformId {
  if (!osName) return "other";
  if (osName === "Windows") return "windows";
  if (osName === "macOS") return "mac";
  if (LINUX_OS.has(osName)) return "linux";
  return "other";
}

function normalizeArch(architecture: string | undefined): ArchId {
  if (architecture === "amd64") return "x64";
  if (architecture === "arm64") return "arm64";
  return "other";
}

export function usePlatformInfo(): PlatformInfo | null {
  const [info, setInfo] = useState<PlatformInfo | null>(null);

  useEffect(() => {
    let active = true;
    const result = new UAParser().getResult();

    Promise.resolve(result.withClientHints())
      .then((resolved) => {
        if (!active) return;
        setInfo({
          platform: normalizePlatform(resolved.os.name),
          arch: normalizeArch(resolved.cpu.architecture),
        });
      })
      .catch(() => {
        if (!active) return;
        setInfo({
          platform: normalizePlatform(result.os.name),
          arch: normalizeArch(result.cpu.architecture),
        });
      });

    return () => {
      active = false;
    };
  }, []);

  return info;
}
