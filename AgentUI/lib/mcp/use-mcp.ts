"use client"

import * as React from "react"
import type { AssistantRuntime } from "@assistant-ui/react"

import { McpClient } from "./client"
import { McpModelContextProvider } from "./model-context-provider"
import { createBridgeTransport, waitForBridge } from "./transport"
import { buildToolMap } from "./tools"
import type { McpTool } from "./types"
import { useMcpStatusStore } from "./status-store"

export type McpStatus =
  | "waiting"
  | "connecting"
  | "ready"
  | "error"
  | "exited"

export type McpState = {
  status: McpStatus
  tools: McpTool[]
  error: string | null
}

const INITIAL_STATE: McpState = {
  status: "waiting",
  tools: [],
  error: null,
}

export function useMcp(runtime: AssistantRuntime): McpState {
  const [state, setState] = React.useState<McpState>(INITIAL_STATE)
  const setStatus = useMcpStatusStore((s) => s.setStatus)

  React.useEffect(() => {
    setStatus({
      status: state.status,
      toolCount: state.tools.length,
      error: state.error,
    })
  }, [state, setStatus])

  React.useEffect(() => {
    let cancelled = false
    let client: McpClient | null = null
    const provider = new McpModelContextProvider()
    const unregister = runtime.registerModelContextProvider(provider)

    const apply = (next: McpState) => {
      if (!cancelled) setState(next)
    }

    const connect = async () => {
      apply(INITIAL_STATE)

      try {
        const bridge = await waitForBridge()
        if (cancelled) return

        const transport = createBridgeTransport(bridge)
        client = new McpClient(transport)

        apply({ status: "connecting", tools: [], error: null })

        await client.initialize()
        if (cancelled) {
          client.close()
          return
        }

        if (!client.supportsTools()) {
          provider.clear()
          apply({ status: "ready", tools: [], error: null })
          return
        }

        const tools = await client.listTools()
        if (cancelled) {
          client.close()
          return
        }

        provider.setTools(buildToolMap(client, tools))
        apply({ status: "ready", tools, error: null })
      } catch (err) {
        if (cancelled) return
        provider.clear()
        apply({
          status: "error",
          tools: [],
          error: err instanceof Error ? err.message : String(err),
        })
      }
    }

    void connect()

    return () => {
      cancelled = true
      unregister()
      provider.clear()
      if (client) {
        client.close()
        client = null
      }
    }
  }, [runtime])

  return state
}
