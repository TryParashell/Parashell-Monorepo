"use client";

import {
  memo,
  useCallback,
  useRef,
  useState,
  type PropsWithChildren,
} from "react";
import { ChevronDownIcon } from "lucide-react";
import { useAuiState, useScrollLock } from "@assistant-ui/react";
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@/components/ui/collapsible";
import { WorkingLabel } from "@/components/assistant-ui/working-label";
import { useActiveDuration } from "@/hooks/use-active-duration";
import {
  TOP_LEVEL_TOOLTIP_KEY,
  sanitizeTopLevelTooltip,
} from "@/lib/mcp/tools";
import { cn } from "@/lib/utils";

const ANIMATION_DURATION = 200;

type WorkingGroupProps = PropsWithChildren<{
  indices: readonly number[];
}>;

function WorkingGroupImpl({ indices, children }: WorkingGroupProps) {
  const lastIndex = indices[indices.length - 1];

  const active = useAuiState((s) => {
    if (s.message.status?.type !== "running") return false;
    return s.message.parts.length - 1 === lastIndex;
  });

  const activeLabel = useAuiState((s) => {
    if (s.message.status?.type !== "running") return "Working";
    const parts = s.message.parts;
    if (parts.length - 1 !== lastIndex) return "Working";
    const part = parts[lastIndex];
    if (part?.type === "reasoning") return "Thinking";
    if (part?.type === "tool-call") {
      const args = part.args as Record<string, unknown> | undefined;
      return (
        sanitizeTopLevelTooltip(args?.[TOP_LEVEL_TOOLTIP_KEY]) ?? "Working"
      );
    }
    return "Working";
  });

  const duration = useActiveDuration(active);

  const collapsibleRef = useRef<HTMLDivElement>(null);
  const lockScroll = useScrollLock(collapsibleRef, ANIMATION_DURATION);
  const [open, setOpen] = useState(false);

  const handleOpenChange = useCallback(
    (next: boolean) => {
      if (!next) lockScroll();
      setOpen(next);
    },
    [lockScroll],
  );

  return (
    <Collapsible
      ref={collapsibleRef}
      data-slot="working-group-root"
      open={open}
      onOpenChange={handleOpenChange}
      className="aui-working-group-root my-2 w-full"
      style={
        {
          "--animation-duration": `${ANIMATION_DURATION}ms`,
        } as React.CSSProperties
      }
    >
      <CollapsibleTrigger
        data-slot="working-group-trigger"
        className="group/trigger flex w-fit cursor-pointer items-center gap-1.5 py-0.5"
      >
        <WorkingLabel
          active={active}
          activeLabel={activeLabel}
          duration={duration}
        />
        <ChevronDownIcon
          data-slot="working-group-trigger-chevron"
          className={cn(
            "size-3 shrink-0 text-foreground/40",
            "transition-transform duration-(--animation-duration) ease-out",
            "group-data-[state=closed]/trigger:-rotate-90",
            "group-data-[state=open]/trigger:rotate-0",
          )}
        />
      </CollapsibleTrigger>
      <CollapsibleContent
        data-slot="working-group-content"
        className={cn(
          "overflow-hidden",
          "data-[state=closed]:animate-collapsible-up",
          "data-[state=open]:animate-collapsible-down",
          "data-[state=closed]:pointer-events-none",
          "data-[state=open]:duration-(--animation-duration)",
          "data-[state=closed]:duration-(--animation-duration)",
        )}
      >
        <div className="mt-1.5 ms-2 flex flex-col gap-0.5 border-s border-border/60 ps-3">
          {children}
        </div>
      </CollapsibleContent>
    </Collapsible>
  );
}

const WorkingGroup = memo(WorkingGroupImpl);
WorkingGroup.displayName = "WorkingGroup";

export { WorkingGroup };
