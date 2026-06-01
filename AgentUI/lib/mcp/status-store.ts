import { create } from "zustand"

import type { McpStatus } from "./use-mcp"

export type McpStatusState = {
  status: McpStatus
  toolCount: number
  error: string | null
  setStatus: (next: {
    status: McpStatus
    toolCount: number
    error: string | null
  }) => void
}

export const useMcpStatusStore = create<McpStatusState>((set) => ({
  status: "waiting",
  toolCount: 0,
  error: null,
  setStatus: (next) =>
    set({
      status: next.status,
      toolCount: next.toolCount,
      error: next.error,
    }),
}))

export function isMcpConnected(status: McpStatus): boolean {
  return status === "ready"
}
