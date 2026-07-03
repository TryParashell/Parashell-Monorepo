import {
  Card,
  CardHeader,
  CardTitle,
  CardDescription,
  CardContent,
} from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import type { PlatformConfig } from "@/lib/downloads";

export function FeaturedDownloadCard({
  config,
  recommendedTargetId,
}: {
  config: PlatformConfig;
  recommendedTargetId: string;
}) {
  const Icon = config.icon;

  return (
    <Card className="ring-2 ring-primary">
      <CardHeader>
        <div className="flex items-center gap-4">
          <Icon className="size-10 text-foreground" />
          <div className="flex flex-col gap-1">
            <CardTitle>{config.name}</CardTitle>
            <CardDescription>Recommended for your system</CardDescription>
          </div>
        </div>
      </CardHeader>
      <CardContent className="flex flex-wrap gap-2">
        {config.targets.map((target) => (
          <Button
            key={target.id}
            variant={target.id === recommendedTargetId ? "default" : "outline"}
          >
            Download {target.archLabel}
          </Button>
        ))}
      </CardContent>
    </Card>
  );
}
