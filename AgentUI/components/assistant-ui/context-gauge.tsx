"use client";

import * as React from "react";
import { useThreadTokenUsage } from "@assistant-ui/react-ai-sdk";

import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import { useModelStore } from "@/lib/model-store";
import { cn } from "@/lib/utils";

const START_ANGLE = -110;
const END_ANGLE = 110;
const SWEEP = END_ANGLE - START_ANGLE;
const SIZE = 22;
const STROKE = 3;
const RADIUS = (SIZE - STROKE) / 2;
const CENTER = SIZE / 2;

function polarToCartesian(angleDeg: number) {
  const rad = (angleDeg * Math.PI) / 180;
  return {
    x: CENTER + RADIUS * Math.sin(rad),
    y: CENTER - RADIUS * Math.cos(rad),
  };
}

function describeArc(startAngle: number, endAngle: number) {
  const start = polarToCartesian(startAngle);
  const end = polarToCartesian(endAngle);
  const largeArc = Math.abs(endAngle - startAngle) > 180 ? 1 : 0;
  return `M ${start.x} ${start.y} A ${RADIUS} ${RADIUS} 0 ${largeArc} 1 ${end.x} ${end.y}`;
}

function formatTokens(value: number): string {
  if (value >= 1_000_000) {
    return `${parseFloat((value / 1_000_000).toFixed(2))}m`;
  }
  if (value >= 1_000) {
    return `${parseFloat((value / 1_000).toFixed(1))}k`;
  }
  return `${value}`;
}

export function ContextGauge({ className }: { className?: string }) {
  const usage = useThreadTokenUsage();
  const selectedModel = useModelStore((s) => s.selectedModel);
  const contextLength = useModelStore(
    (s) => s.models.find((m) => m.id === s.selectedModel)?.contextLength,
  );

  const usedTokens = usage?.totalTokens ?? usage?.inputTokens ?? 0;
  const hasContext = typeof contextLength === "number" && contextLength > 0;
  const fraction = hasContext
    ? Math.min(Math.max(usedTokens / contextLength, 0), 1)
    : 0;
  const percent = Math.round(fraction * 100);

  const referencePath = React.useMemo(
    () => describeArc(START_ANGLE, END_ANGLE),
    [],
  );
  const valuePath = React.useMemo(
    () => describeArc(START_ANGLE, START_ANGLE + SWEEP * fraction),
    [fraction],
  );

  const label =
    usedTokens > 0 && hasContext
      ? `Context ${percent}% used · ${formatTokens(usedTokens)} / ${formatTokens(contextLength)}`
      : selectedModel && hasContext
        ? `Context window ${formatTokens(contextLength)} tokens`
        : "Context usage";

  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <span
          role="img"
          aria-label={label}
          className={cn(
            "flex shrink-0 items-center justify-center text-muted-foreground",
            className,
          )}
        >
          <svg
            width={SIZE}
            height={SIZE}
            viewBox={`0 0 ${SIZE} ${SIZE}`}
            aria-hidden
            className="overflow-visible"
          >
            <path
              d={referencePath}
              fill="none"
              stroke="var(--ps-border-strong)"
              strokeWidth={STROKE}
              strokeLinecap="round"
            />
            {fraction > 0 ? (
              <path
                d={valuePath}
                fill="none"
                stroke="var(--primary)"
                strokeWidth={STROKE}
                strokeLinecap="round"
              />
            ) : null}
          </svg>
        </span>
      </TooltipTrigger>
      <TooltipContent side="top" sideOffset={8}>
        {label}
      </TooltipContent>
    </Tooltip>
  );
}
