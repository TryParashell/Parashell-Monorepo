"use client";

import * as React from "react";
import type { AssistantRuntime, Tool } from "@assistant-ui/react";

export const WAIT_TOOL = "wait";

const MAX_WAIT_SECONDS = 23;
const MIN_WAIT_SECONDS = 0;

type WaitArgs = {
  seconds?: unknown;
  top_lvl_tooltip?: unknown;
};

type WaitResult = {
  success: true;
  requested_seconds: number;
  waited_seconds: number;
};

const parameters: Record<string, unknown> = {
  type: "object",
  additionalProperties: false,
  required: ["seconds", "top_lvl_tooltip"],
  properties: {
    seconds: {
      type: "integer",
      minimum: MIN_WAIT_SECONDS,
      maximum: MAX_WAIT_SECONDS,
      description:
        "How many seconds to wait before continuing, from 0 to 23. Values above 23 are clamped to 23. Use this to pace yourself or to give a running subagent time to make progress before you check in on it.",
    },
    top_lvl_tooltip: {
      type: "string",
      minLength: 1,
      description:
        "A short present-tense label shown to the user while waiting, e.g. 'Waiting for the subagent'.",
    },
  },
};

function clampSeconds(value: unknown): number {
  const numeric =
    typeof value === "number"
      ? value
      : typeof value === "string"
        ? Number.parseFloat(value)
        : NaN;
  if (!Number.isFinite(numeric)) return MIN_WAIT_SECONDS;
  const rounded = Math.round(numeric);
  if (rounded < MIN_WAIT_SECONDS) return MIN_WAIT_SECONDS;
  if (rounded > MAX_WAIT_SECONDS) return MAX_WAIT_SECONDS;
  return rounded;
}

function delay(ms: number, signal?: AbortSignal): Promise<void> {
  return new Promise((resolve) => {
    if (ms <= 0) {
      resolve();
      return;
    }
    const timer = setTimeout(() => {
      cleanup();
      resolve();
    }, ms);
    const onAbort = () => {
      clearTimeout(timer);
      cleanup();
      resolve();
    };
    const cleanup = () => {
      signal?.removeEventListener("abort", onAbort);
    };
    if (signal) {
      if (signal.aborted) {
        onAbort();
        return;
      }
      signal.addEventListener("abort", onAbort, { once: true });
    }
  });
}

function createWaitTool(): Tool {
  return {
    type: "frontend",
    description:
      "Pause for a fixed number of seconds (0 to 23) before your next step, then return. Use it to pace long operations or to let a running subagent make progress before you call check_in_subagent. The wait happens locally and does not consume model tokens while it runs.",
    parameters,
    execute: async (
      rawArgs: WaitArgs,
      context?: { abortSignal?: AbortSignal },
    ): Promise<WaitResult> => {
      const requested = clampSeconds(rawArgs?.seconds);
      const start = Date.now();
      await delay(requested * 1000, context?.abortSignal);
      const waited = Math.round((Date.now() - start) / 1000);
      return {
        success: true,
        requested_seconds: requested,
        waited_seconds: waited,
      };
    },
  } as Tool;
}

export function useWaitTool(runtime: AssistantRuntime): void {
  React.useEffect(() => {
    const tool = createWaitTool();
    const unregister = runtime.registerModelContextProvider({
      getModelContext: () => ({
        tools: { [WAIT_TOOL]: tool },
      }),
    });

    return () => {
      unregister();
    };
  }, [runtime]);
}
