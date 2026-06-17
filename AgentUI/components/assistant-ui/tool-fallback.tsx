"use client";

import { memo, useMemo } from "react";
import Image from "next/image";
import { type ToolCallMessagePartComponent } from "@assistant-ui/react";
import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import {
  TOP_LEVEL_TOOLTIP_KEY,
  sanitizeTopLevelTooltip,
} from "@/lib/mcp/tools";
import { cn } from "@/lib/utils";

const TCONTROL_ICON_COUNT = 4;

function formatToolName(toolName: string): string {
  return toolName
    .replace(/_/g, " ")
    .split(" ")
    .map((word) =>
      word.length > 0 ? word.charAt(0).toUpperCase() + word.slice(1) : word,
    )
    .join(" ");
}

function pickIconIndex(toolName: string): number {
  let hash = 0;
  for (let i = 0; i < toolName.length; i++) {
    hash = (hash * 31 + toolName.charCodeAt(i)) | 0;
  }
  return (Math.abs(hash) % TCONTROL_ICON_COUNT) + 1;
}

const ToolFallbackImpl: ToolCallMessagePartComponent = ({ toolName, args }) => {
  const label = useMemo(() => formatToolName(toolName), [toolName]);
  const iconSrc = useMemo(
    () => `/ui-assets/icons/TControl-${pickIconIndex(toolName)}.svg`,
    [toolName],
  );

  const tooltip = useMemo(() => {
    const value = (args as Record<string, unknown> | undefined)?.[
      TOP_LEVEL_TOOLTIP_KEY
    ];
    return sanitizeTopLevelTooltip(value);
  }, [args]);

  if (!tooltip) return null;

  return (
    <div
      data-slot="tool-fallback-root"
      className="aui-tool-fallback-root mb-3 w-full"
    >
      <Tooltip>
        <TooltipTrigger asChild>
          <div
            data-slot="tool-fallback-trigger"
            aria-disabled
            className={cn(
              "aui-tool-fallback-trigger flex w-fit items-center gap-1.5 py-0.5 opacity-50",
              "cursor-default select-none",
            )}
          >
            <Image
              src={iconSrc}
              alt=""
              aria-hidden
              width={14}
              height={14}
              data-slot="tool-fallback-trigger-icon"
              className="aui-tool-fallback-trigger-icon size-3.5 shrink-0"
            />
            <span
              data-slot="tool-fallback-trigger-label"
              className="text-xs text-foreground/40"
            >
              {label}
            </span>
          </div>
        </TooltipTrigger>
        <TooltipContent side="top" sideOffset={6}>
          {tooltip}
        </TooltipContent>
      </Tooltip>
    </div>
  );
};

const ToolFallback = memo(ToolFallbackImpl);

ToolFallback.displayName = "ToolFallback";

export { ToolFallback };
