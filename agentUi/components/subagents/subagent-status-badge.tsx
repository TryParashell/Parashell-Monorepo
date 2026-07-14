"use client";

import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";
import type { SubagentStatus } from "@/lib/subagents/types";

const STATUS_META: Record<
  SubagentStatus,
  { label: string; className: string }
> = {
  pending: {
    label: "Queued",
    className: "border-border text-muted-foreground",
  },
  running: {
    label: "Running",
    className: "border-primary/50 bg-primary/10 text-primary",
  },
  waiting: {
    label: "Waiting",
    className: "border-primary/40 bg-primary/5 text-primary",
  },
  completed: {
    label: "Completed",
    className:
      "border-emerald-500/50 bg-emerald-500/10 text-emerald-600 dark:text-emerald-400",
  },
  failed: {
    label: "Failed",
    className: "border-destructive/50 bg-destructive/10 text-destructive",
  },
  killed: {
    label: "Stopped",
    className: "border-border bg-muted text-muted-foreground",
  },
};

export function SubagentStatusBadge({
  status,
  className,
}: {
  status: SubagentStatus;
  className?: string;
}) {
  const meta = STATUS_META[status];
  return (
    <Badge
      variant="outline"
      className={cn("gap-1 text-[0.6875rem]", meta.className, className)}
    >
      {status === "running" && (
        <span className="size-1.5 animate-pulse rounded-full bg-current" />
      )}
      {meta.label}
    </Badge>
  );
}
