"use client";

import * as React from "react";
import { useAuiState } from "@assistant-ui/react";
import { getThreadMessageTokenUsage } from "@assistant-ui/react-ai-sdk";
import { InfoIcon } from "@phosphor-icons/react";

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

type StatsCustomMetadata = {
  modelId?: string;
  ttftMs?: number;
  totalMs?: number;
  clientTotalMs?: number;
  timingId?: string;
};

const STAT_BUTTON_CLASS =
  "flex size-6 items-center justify-center rounded-md p-1 text-muted-foreground transition-colors hover:bg-accent hover:text-foreground focus-visible:ring-[3px] focus-visible:ring-ring/50 focus-visible:outline-none";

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
  return <MessageTimingInfo />;
}
