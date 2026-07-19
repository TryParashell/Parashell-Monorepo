"use client";

import {
  memo,
  useCallback,
  useMemo,
  useRef,
  useState,
  type PropsWithChildren,
} from "react";
import Image from "next/image";
import { ChevronDownIcon } from "lucide-react";
import { useAuiState, useScrollLock } from "@assistant-ui/react";
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@/components/ui/collapsible";
import { WorkingLabel } from "@/components/assistant-ui/working-label";
import { useActiveDuration } from "@/hooks/use-active-duration";
import { randomToolIconSrc } from "@/lib/tool-display";
import {
  TOP_LEVEL_TOOLTIP_KEY,
  sanitizeTopLevelTooltip,
} from "@/lib/mcp/tools";
import { cn } from "@/lib/utils";

const ANIMATION_DURATION = 200;

type ToolCallsGroupProps = PropsWithChildren<{
  indices: readonly number[];
}>;

function ToolCallsGroupImpl({ indices, children }: ToolCallsGroupProps) {
  const iconSrc = useMemo(() => randomToolIconSrc(), []);
  const count = indices.length;
  const lastIndex = indices[count - 1];

  const active = useAuiState((s) => {
    if (s.message.status?.type !== "running") return false;
    return s.message.parts.length - 1 === lastIndex;
  });

  const activeTooltip = useAuiState((s) => {
    if (s.message.status?.type !== "running") return null;
    if (s.message.parts.length - 1 !== lastIndex) return null;
    const part = s.message.parts[lastIndex];
    if (part?.type !== "tool-call") return null;
    const args = part.args as Record<string, unknown> | undefined;
    return sanitizeTopLevelTooltip(args?.[TOP_LEVEL_TOOLTIP_KEY]);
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
      data-slot="tool-calls-group-root"
      open={open}
      onOpenChange={handleOpenChange}
      className="aui-tool-calls-group-root my-2 w-full"
      style={
        {
          "--animation-duration": `${ANIMATION_DURATION}ms`,
        } as React.CSSProperties
      }
    >
      <CollapsibleTrigger
        data-slot="tool-calls-group-trigger"
        className={cn(
          "group/trigger flex w-fit cursor-pointer items-center gap-1.5 py-0.5 opacity-60 transition-opacity hover:opacity-80",
        )}
      >
        <Image
          src={iconSrc}
          alt=""
          aria-hidden
          width={14}
          height={14}
          data-slot="tool-calls-group-trigger-icon"
          className="aui-tool-calls-group-trigger-icon size-3.5 shrink-0"
        />
        <WorkingLabel
          active={active}
          activeLabel={activeTooltip ?? "Working"}
          duration={duration}
        />
        <ChevronDownIcon
          data-slot="tool-calls-group-trigger-chevron"
          className={cn(
            "size-3 shrink-0 text-foreground/40",
            "transition-transform duration-(--animation-duration) ease-out",
            "group-data-[state=closed]/trigger:-rotate-90",
            "group-data-[state=open]/trigger:rotate-0",
          )}
        />
      </CollapsibleTrigger>
      <CollapsibleContent
        data-slot="tool-calls-group-content"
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

const ToolCallsGroup = memo(ToolCallsGroupImpl);
ToolCallsGroup.displayName = "ToolCallsGroup";

export { ToolCallsGroup };
