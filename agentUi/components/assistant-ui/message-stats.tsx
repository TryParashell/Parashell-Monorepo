"use client";

import * as React from "react";
import { useAuiState } from "@assistant-ui/react";
import { getThreadMessageTokenUsage } from "@assistant-ui/react-ai-sdk";
import { CurrencyDollarIcon, InfoIcon } from "@phosphor-icons/react";

import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import {
  calculateTokensPerSecond,
  getDisplayedTotalMs,
  toFiniteDuration,
} from "@/lib/chat-timing";
import { useModelStore } from "@/lib/model-store";

type StatsCustomMetadata = {
  modelId?: string;
  ttftMs?: number;
  totalMs?: number;
  clientTotalMs?: number;
  timingId?: string;
  costUsd?: number;
};

function normalizeModelId(id: string | undefined): string {
  if (!id) return "";
  return id.startsWith("openrouter/") ? id.slice("openrouter/".length) : id;
}

function modelIdsMatch(a: string | undefined, b: string | undefined): boolean {
  if (!a || !b) return false;
  return a === b || normalizeModelId(a) === normalizeModelId(b);
}

const STAT_BUTTON_CLASS =
  "flex size-6 items-center justify-center rounded-md p-1 text-muted-foreground transition-colors hover:bg-accent hover:text-foreground focus-visible:ring-[3px] focus-visible:ring-ring/50 focus-visible:outline-none";

function formatCost(value: number): string {
  if (!Number.isFinite(value) || value <= 0) {
    return "$0.00";
  }
  const decimals = value >= 1 ? 2 : value >= 0.01 ? 4 : 6;
  return `$${value.toFixed(decimals)}`;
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

function useMessageStats() {
  const role = useAuiState((s) => s.message.role);
  const metadata = useAuiState((s) => s.message.metadata);
  const usage = getThreadMessageTokenUsage({ role, metadata });
  const custom = (metadata?.custom ?? {}) as StatsCustomMetadata;
  return { usage, custom };
}

function MessageCost() {
  const { usage, custom } = useMessageStats();
  const models = useModelStore((s) => s.models);
  const selectedModel = useModelStore((s) => s.selectedModel);

  const authoritativeCost =
    typeof custom.costUsd === "number" && Number.isFinite(custom.costUsd)
      ? custom.costUsd
      : undefined;

  const model =
    models.find((m) => modelIdsMatch(m.id, custom.modelId)) ??
    models.find((m) => m.id === selectedModel);

  const inputRate = model?.inputCostPerMillion;
  const outputRate = model?.outputCostPerMillion;

  const inputTokens = usage?.inputTokens ?? 0;
  const outputTokens = usage?.outputTokens ?? 0;

  const hasEstimate =
    !!usage && typeof inputRate === "number" && typeof outputRate === "number";
  const estInputCost = hasEstimate
    ? (inputTokens / 1_000_000) * inputRate!
    : undefined;
  const estOutputCost = hasEstimate
    ? (outputTokens / 1_000_000) * outputRate!
    : undefined;
  const estTotalCost =
    estInputCost !== undefined && estOutputCost !== undefined
      ? estInputCost + estOutputCost
      : undefined;

  const displayCost = authoritativeCost ?? estTotalCost;
  if (displayCost === undefined) {
    return null;
  }

  const totalLabel = authoritativeCost !== undefined ? "Cost" : "Estimated";

  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <span
          role="img"
          aria-label={`${totalLabel} cost ${formatCost(displayCost)}`}
          tabIndex={0}
          className={STAT_BUTTON_CLASS}
        >
          <CurrencyDollarIcon className="size-4" weight="bold" aria-hidden />
        </span>
      </TooltipTrigger>
      <TooltipContent side="top" sideOffset={8}>
        <div className="flex flex-col gap-0.5 text-left">
          {usage ? (
            <>
              <span>
                Input: {inputTokens.toLocaleString()} tok
                {estInputCost !== undefined
                  ? ` · ${formatCost(estInputCost)}`
                  : ""}
              </span>
              <span>
                Output: {outputTokens.toLocaleString()} tok
                {estOutputCost !== undefined
                  ? ` · ${formatCost(estOutputCost)}`
                  : ""}
              </span>
            </>
          ) : null}
          <span>
            {totalLabel}: {formatCost(displayCost)}
          </span>
        </div>
      </TooltipContent>
    </Tooltip>
  );
}

function MessageTimingInfo() {
  const { usage, custom } = useMessageStats();

  const ttftMs = toFiniteDuration(custom.ttftMs);
  const serverTotalMs = toFiniteDuration(custom.totalMs);
  const displayedTotalMs = getDisplayedTotalMs(custom);
  const outputTokens = usage?.outputTokens;

  if (ttftMs === undefined && displayedTotalMs === undefined) {
    return null;
  }

  const tps = calculateTokensPerSecond(outputTokens, serverTotalMs, ttftMs);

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
        <div className="flex flex-col gap-0.5 text-left tabular-nums">
          <span>
            TTFT: {ttftMs === undefined ? "—" : `${Math.round(ttftMs)}ms`}
          </span>
          <span>TPS: {tps === undefined ? "—" : tps.toFixed(1)}</span>
          <span>
            Total Time:{" "}
            {displayedTotalMs === undefined
              ? "—"
              : formatDuration(displayedTotalMs)}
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
