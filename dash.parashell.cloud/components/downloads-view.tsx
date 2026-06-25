"use client";

import { TriangleAlert } from "lucide-react";
import { Alert, AlertTitle, AlertDescription } from "@/components/ui/alert";
import { Skeleton } from "@/components/ui/skeleton";
import { FeaturedDownloadCard } from "@/components/featured-download-card";
import { DownloadCard } from "@/components/download-card";
import { usePlatformInfo } from "@/hooks/use-platform";
import {
  SUPPORTED_PLATFORMS,
  getPlatformConfig,
  getRecommendedTargetId,
} from "@/lib/downloads";

export function DownloadsView() {
  const info = usePlatformInfo();

  if (!info) {
    return (
      <div className="flex flex-col gap-6">
        <Skeleton className="h-36 w-full rounded-xl" />
        <div className="grid gap-4 sm:grid-cols-2">
          <Skeleton className="h-40 w-full rounded-xl" />
          <Skeleton className="h-40 w-full rounded-xl" />
        </div>
      </div>
    );
  }

  const detected =
    info.platform === "other" ? undefined : getPlatformConfig(info.platform);
  const others = SUPPORTED_PLATFORMS.filter(
    (platform) => platform.id !== detected?.id,
  );

  return (
    <div className="flex flex-col gap-6">
      {detected ? (
        <FeaturedDownloadCard
          config={detected}
          recommendedTargetId={getRecommendedTargetId(detected, info.arch)}
        />
      ) : (
        <Alert variant="destructive">
          <TriangleAlert />
          <AlertTitle>Platform not supported</AlertTitle>
          <AlertDescription>
            We couldn&apos;t match your device to a supported platform.
            Parashell is available for Windows (x86-64), macOS (Apple Silicon),
            and Linux (x86-64 and ARM64).
          </AlertDescription>
        </Alert>
      )}
      <div
        className={
          others.length === 3
            ? "grid gap-4 sm:grid-cols-3"
            : "grid gap-4 sm:grid-cols-2"
        }
      >
        {others.map((platform) => (
          <DownloadCard key={platform.id} config={platform} />
        ))}
      </div>
    </div>
  );
}
