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

const SIZE = 18;
const STROKE = 2.5;
const RADIUS = (SIZE - STROKE) / 2;
const CENTER = SIZE / 2;
const CIRCUMFERENCE = 2 * Math.PI * RADIUS;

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
  const isWarning = fraction >= 0.85;
  const valueColor = isWarning ? "var(--ps-warning)" : "var(--primary)";
  const displayFraction = fraction > 0 ? Math.max(fraction, 0.03) : 0;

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
            className="-rotate-90"
          >
            <circle
              cx={CENTER}
              cy={CENTER}
              r={RADIUS}
              fill="none"
              stroke="var(--ps-border-strong)"
              strokeWidth={STROKE}
            />
            {fraction > 0 ? (
              <circle
                cx={CENTER}
                cy={CENTER}
                r={RADIUS}
                fill="none"
                stroke={valueColor}
                strokeWidth={STROKE}
                strokeLinecap="round"
                strokeDasharray={CIRCUMFERENCE}
                strokeDashoffset={CIRCUMFERENCE * (1 - displayFraction)}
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
