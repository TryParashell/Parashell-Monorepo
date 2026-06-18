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
import { formatToolName, toolIconSrc } from "@/lib/tool-display";
import { cn } from "@/lib/utils";

const ToolFallbackImpl: ToolCallMessagePartComponent = ({ toolName, args }) => {
  const label = useMemo(() => formatToolName(toolName), [toolName]);
  const iconSrc = useMemo(() => toolIconSrc(toolName), [toolName]);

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
