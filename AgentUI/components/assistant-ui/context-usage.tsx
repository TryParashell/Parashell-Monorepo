"use client"

import * as React from "react"
import { useThreadTokenUsage } from "@assistant-ui/react-ai-sdk"
import { Gauge } from "@phosphor-icons/react/dist/csr/Gauge"
import { Brain } from "@phosphor-icons/react/dist/csr/Brain"
import { Lightning } from "@phosphor-icons/react/dist/csr/Lightning"
import { Stack } from "@phosphor-icons/react/dist/csr/Stack"

import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from "@/components/ui/tooltip"
import { cn, compactNumber } from "@/lib/utils"

const DEFAULT_CONTEXT_WINDOW = 128_000

export type ContextUsageMeterProps = {
  contextWindow?: number
  className?: string
}

function gaugeColor(ratio: number): string {
  if (ratio >= 0.9) return "var(--ps-error)"
  if (ratio >= 0.75) return "var(--ps-warning)"
  if (ratio >= 0.5) return "var(--ps-caution)"
  return "var(--ps-accent)"
}

export function ContextUsageMeter({
  contextWindow = DEFAULT_CONTEXT_WINDOW,
  className,
}: ContextUsageMeterProps) {
  const usage = useThreadTokenUsage()
  const used = usage?.totalTokens ?? 0
  const ratio = Math.min(used / contextWindow, 1)
  const percent = Math.round(ratio * 100)

  const radius = 30
  const stroke = 6
  const circumference = 2 * Math.PI * radius
  const dash = circumference * ratio
  const color = gaugeColor(ratio)

  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <div
          className={cn(
            "flex items-center gap-3 rounded-lg border border-sidebar-border bg-card/40 px-3 py-2.5 text-left",
            className
          )}
          role="meter"
          aria-valuemin={0}
          aria-valuemax={contextWindow}
          aria-valuenow={used}
          aria-label={`Context usage: ${percent} percent`}
        >
          <div className="relative size-[72px] shrink-0">
            <svg
              viewBox="0 0 72 72"
              className="size-full -rotate-90"
              aria-hidden
            >
              <circle
                cx="36"
                cy="36"
                r={radius}
                fill="none"
                strokeWidth={stroke}
                className="stroke-muted"
              />
              <circle
                cx="36"
                cy="36"
                r={radius}
                fill="none"
                strokeWidth={stroke}
                strokeLinecap="round"
                stroke={color}
                strokeDasharray={`${dash} ${circumference}`}
                style={{ transition: "stroke-dasharray 0.5s ease, stroke 0.3s ease" }}
              />
            </svg>
            <div className="absolute inset-0 flex flex-col items-center justify-center">
              <Gauge className="size-4 text-muted-foreground" weight="duotone" />
              <span className="mt-0.5 text-sm font-semibold tabular-nums leading-none">
                {percent}%
              </span>
            </div>
          </div>

          <div className="flex min-w-0 flex-1 flex-col gap-1">
            <span className="text-xs font-medium text-sidebar-foreground">
              Context Usage
            </span>
            <span className="text-xs tabular-nums text-muted-foreground">
              {compactNumber(used)} / {compactNumber(contextWindow)} tokens
            </span>
            <div className="mt-0.5 flex flex-wrap gap-x-3 gap-y-0.5 text-[11px] text-muted-foreground">
              <span className="inline-flex items-center gap-1">
                <Stack className="size-3" weight="duotone" />
                {compactNumber(usage?.inputTokens ?? 0)} in
              </span>
              <span className="inline-flex items-center gap-1">
                <Lightning className="size-3" weight="duotone" />
                {compactNumber(usage?.outputTokens ?? 0)} out
              </span>
              {!!usage?.reasoningTokens && (
                <span className="inline-flex items-center gap-1">
                  <Brain className="size-3" weight="duotone" />
                  {compactNumber(usage.reasoningTokens)} reason
                </span>
              )}
            </div>
          </div>
        </div>
      </TooltipTrigger>
      <TooltipContent side="top" className="max-w-64">
        <div className="flex flex-col gap-1">
          <span className="font-medium">
            {compactNumber(used)} of {compactNumber(contextWindow)} tokens used
          </span>
          <span className="text-background/70">
            Input {compactNumber(usage?.inputTokens ?? 0)} · Output{" "}
            {compactNumber(usage?.outputTokens ?? 0)}
            {usage?.cachedInputTokens
              ? ` · Cached ${compactNumber(usage.cachedInputTokens)}`
              : ""}
          </span>
        </div>
      </TooltipContent>
    </Tooltip>
  )
}
