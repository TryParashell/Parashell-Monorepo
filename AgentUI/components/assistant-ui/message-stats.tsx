"use client";

import * as React from "react";
import { useAuiState, useMessageTiming } from "@assistant-ui/react";
import { getThreadMessageTokenUsage } from "@assistant-ui/react-ai-sdk";
import { CurrencyDollarIcon, InfoIcon } from "@phosphor-icons/react";

import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import { useModelStore } from "@/lib/model-store";

const STAT_BUTTON_CLASS =
  "flex size-6 items-center justify-center rounded-md p-1 text-muted-foreground transition-colors hover:bg-accent hover:text-foreground focus-visible:ring-[3px] focus-visible:ring-ring/50 focus-visible:outline-none";

function roundUpToCents(value: number): number {
  return Math.ceil(value * 100) / 100;
}

function formatDuration(ms: number): string {
  if (ms < 60_000) {
    return `${parseFloat((ms / 1000).toFixed(2))}s`;
  }
  if (ms < 3_600_000) {
    return `${parseFloat((ms / 60_000).toFixed(2))}m`;
  }
  return `${parseFloat((ms / 3_600_000).toFixed(2))}h`;
}

function MessageCost() {
  const metadata = useAuiState((s) => s.message.metadata);
  const role = useAuiState((s) => s.message.role);
  const models = useModelStore((s) => s.models);
  const selectedModel = useModelStore((s) => s.selectedModel);

  const usage = getThreadMessageTokenUsage({ role, metadata });
  const modelId = (metadata as { modelId?: string } | undefined)?.modelId;
  const model =
    models.find((m) => m.id === modelId) ??
    models.find((m) => m.id === selectedModel);

  const inputRate = model?.inputCostPerMillion;
  const outputRate = model?.outputCostPerMillion;

  if (
    !usage ||
    typeof inputRate !== "number" ||
    typeof outputRate !== "number"
  ) {
    return null;
  }

  const inputTokens = usage.inputTokens ?? 0;
  const outputTokens = usage.outputTokens ?? 0;
  const rawCost =
    (inputTokens / 1_000_000) * inputRate +
    (outputTokens / 1_000_000) * outputRate;
  const cost = roundUpToCents(rawCost);

  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <span
          role="img"
          aria-label={`Estimated cost $${cost.toFixed(2)}`}
          tabIndex={0}
          className={STAT_BUTTON_CLASS}
        >
          <CurrencyDollarIcon className="size-4" weight="bold" aria-hidden />
        </span>
      </TooltipTrigger>
      <TooltipContent side="top" sideOffset={8}>
        {`$${cost.toFixed(2)}`}
      </TooltipContent>
    </Tooltip>
  );
}

function MessageTimingInfo() {
  const timing = useMessageTiming();

  if (!timing) return null;

  const ttft =
    typeof timing.firstTokenTime === "number"
      ? Math.max(0, Math.round(timing.firstTokenTime - timing.streamStartTime))
      : undefined;
  const tps = timing.tokensPerSecond;
  const total = timing.totalStreamTime;

  if (ttft === undefined && tps === undefined && total === undefined) {
    return null;
  }

  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <span
          role="img"
          aria-label="Response timing"
          tabIndex={0}
          className={STAT_BUTTON_CLASS}
        >
          <InfoIcon className="size-4" weight="bold" aria-hidden />
        </span>
      </TooltipTrigger>
      <TooltipContent side="top" sideOffset={8}>
        <div className="flex flex-col gap-0.5 text-left">
          <span>TTFT: {ttft === undefined ? "—" : `${ttft}ms`}</span>
          <span>TPS: {tps === undefined ? "—" : tps.toFixed(1)}</span>
          <span>
            Total Time: {total === undefined ? "—" : formatDuration(total)}
          </span>
        </div>
      </TooltipContent>
    </Tooltip>
  );
}

export function MessageStats() {
  return (
    <>
      <MessageCost />
      <MessageTimingInfo />
    </>
  );
}
