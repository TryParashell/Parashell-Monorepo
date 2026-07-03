"use client";

import * as React from "react";
import type { AssistantRuntime } from "@assistant-ui/react";

import { McpModelContextProvider } from "./model-context-provider";
import { mcpConnection } from "./connection";
import { buildToolMap } from "./tools";
import type { McpTool } from "./types";
import { useMcpStatusStore } from "./status-store";

export type McpStatus = "waiting" | "connecting" | "ready" | "error" | "exited";

export type McpState = {
  status: McpStatus;
  tools: McpTool[];
  error: string | null;
};

const INITIAL_STATE: McpState = {
  status: "waiting",
  tools: [],
  error: null,
};

export function useMcp(runtime: AssistantRuntime): McpState {
  const [state, setState] = React.useState<McpState>(INITIAL_STATE);
  const setStatus = useMcpStatusStore((s) => s.setStatus);

  React.useEffect(() => {
    setStatus({
      status: state.status,
      toolCount: state.tools.length,
      error: state.error,
    });
  }, [state, setStatus]);

  React.useEffect(() => {
    let cancelled = false;
    const provider = new McpModelContextProvider();
    const unregister = runtime.registerModelContextProvider(provider);

    const loadTools = async () => {
      try {
        const client = await mcpConnection.getClient();
        if (cancelled) return;

        if (!client.supportsTools()) {
          provider.clear();
          setState({ status: "ready", tools: [], error: null });
          return;
        }

        const tools = await client.listTools();
        if (cancelled) return;

        provider.setTools(buildToolMap(client, tools));
        setState({ status: "ready", tools, error: null });
      } catch (err) {
        if (cancelled) return;
        provider.clear();
        setState({
          status: "error",
          tools: [],
          error: err instanceof Error ? err.message : String(err),
        });
      }
    };

    const unsubscribe = mcpConnection.subscribe((conn) => {
      if (cancelled) return;
      if (conn.status === "ready") {
        void loadTools();
        return;
      }
      if (conn.status === "error") {
        provider.clear();
        setState({ status: "error", tools: [], error: conn.error });
        return;
      }
      const nextStatus: McpStatus =
        conn.status === "connecting" ? "connecting" : "waiting";
      setState((current) =>
        current.status === "ready"
          ? current
          : { status: nextStatus, tools: [], error: null },
      );
    });

    void mcpConnection.getClient().catch(() => undefined);

    return () => {
      cancelled = true;
      unsubscribe();
      unregister();
      provider.clear();
    };
  }, [runtime]);

  return state;
}
