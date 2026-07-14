"use client";

import * as React from "react";
import type { AssistantRuntime } from "@assistant-ui/react";

import { McpModelContextProvider } from "@/lib/mcp/model-context-provider";
import { mcpConnection } from "@/lib/mcp/connection";
import { buildToolMap } from "@/lib/mcp/tools";

export function useSharedMcpTools(runtime: AssistantRuntime): void {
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
          return;
        }
        const tools = await client.listTools();
        if (cancelled) return;
        provider.setTools(buildToolMap(client, tools));
      } catch {
        if (cancelled) return;
        provider.clear();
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
      }
    });

    void mcpConnection.getClient().catch(() => undefined);

    return () => {
      cancelled = true;
      unsubscribe();
      unregister();
      provider.clear();
    };
  }, [runtime]);
}
