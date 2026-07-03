import { Card, CardHeader, CardTitle, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import type { PlatformConfig } from "@/lib/downloads";

export function DownloadCard({ config }: { config: PlatformConfig }) {
  const Icon = config.icon;

  return (
    <Card>
      <CardHeader>
        <div className="flex items-center gap-3">
          <Icon className="size-8 text-foreground" />
          <CardTitle>{config.name}</CardTitle>
        </div>
      </CardHeader>
      <CardContent className="flex flex-col gap-2">
        {config.targets.map((target) => (
          <Button key={target.id} variant="outline" className="w-full">
            Download {target.archLabel}
          </Button>
        ))}
      </CardContent>
    </Card>
  );
}
