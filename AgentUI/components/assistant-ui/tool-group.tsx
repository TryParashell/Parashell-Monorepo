"use client";

import {
  memo,
  useCallback,
  useEffect,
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
import { formatToolName, toolIconSrc } from "@/lib/tool-display";
import { cn } from "@/lib/utils";

const ANIMATION_DURATION = 200;

type ToolCallGroupProps = PropsWithChildren<{
  toolName: string;
  indices: readonly number[];
}>;

function ToolCallGroupImpl({
  toolName,
  indices,
  children,
}: ToolCallGroupProps) {
  const label = formatToolName(toolName);
  const iconSrc = toolIconSrc(toolName);
  const count = indices.length;
  const lastIndex = indices[count - 1];

  const active = useAuiState((s) => {
    if (s.message.status?.type !== "running") return false;
    return s.message.parts.length - 1 === lastIndex;
  });

  const collapsibleRef = useRef<HTMLDivElement>(null);
  const lockScroll = useScrollLock(collapsibleRef, ANIMATION_DURATION);
  const [open, setOpen] = useState(active);
  const prevActiveRef = useRef(active);

  useEffect(() => {
    if (active !== prevActiveRef.current) {
      prevActiveRef.current = active;
      setOpen(active);
    }
  }, [active]);

  const handleOpenChange = useCallback(
    (next: boolean) => {
      if (!next) lockScroll();
      setOpen(next);
    },
    [lockScroll],
  );

  if (count <= 1) return <>{children}</>;

  return (
    <Collapsible
      ref={collapsibleRef}
      data-slot="tool-group-root"
      open={open}
      onOpenChange={handleOpenChange}
      className="aui-tool-group-root mb-3 w-full"
      style={
        {
          "--animation-duration": `${ANIMATION_DURATION}ms`,
        } as React.CSSProperties
      }
    >
      <CollapsibleTrigger
        data-slot="tool-group-trigger"
        className={cn(
          "group/trigger flex w-fit cursor-pointer items-center gap-1.5 py-0.5 opacity-50 transition-opacity hover:opacity-70",
        )}
      >
        <Image
          src={iconSrc}
          alt=""
          aria-hidden
          width={14}
          height={14}
          data-slot="tool-group-trigger-icon"
          className="aui-tool-group-trigger-icon size-3.5 shrink-0"
        />
        {active ? (
          <span
            data-slot="tool-group-trigger-label"
            className="shimmer text-xs"
            style={
              {
                color: "#BF364C",
                "--shimmer-color": "#6647B4",
              } as React.CSSProperties
            }
          >
            {label}
          </span>
        ) : (
          <span
            data-slot="tool-group-trigger-label"
            className="text-xs text-foreground/40"
          >
            {label}
          </span>
        )}
        <span className="text-xs tabular-nums text-foreground/30">{count}</span>
        <ChevronDownIcon
          data-slot="tool-group-trigger-chevron"
          className={cn(
            "size-3 shrink-0 text-foreground/40",
            "transition-transform duration-(--animation-duration) ease-out",
            "group-data-[state=closed]/trigger:-rotate-90",
            "group-data-[state=open]/trigger:rotate-0",
          )}
        />
      </CollapsibleTrigger>
      <CollapsibleContent
        data-slot="tool-group-content"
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

const ToolCallGroup = memo(ToolCallGroupImpl);
ToolCallGroup.displayName = "ToolCallGroup";

export { ToolCallGroup };
