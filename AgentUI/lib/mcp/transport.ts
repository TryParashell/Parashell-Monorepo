import type { McpBridge, McpTransport } from "./types"

const READY_EVENT = "mcp-ready"
const BRIDGE_WAIT_TIMEOUT_MS = 30000
const BRIDGE_POLL_INTERVAL_MS = 100

export function isBridgeAvailable(): boolean {
  return typeof window !== "undefined" && !!window.mcp
}

export function waitForBridge(
  timeoutMs: number = BRIDGE_WAIT_TIMEOUT_MS
): Promise<McpBridge> {
  return new Promise((resolve, reject) => {
    if (typeof window === "undefined") {
      reject(new Error("MCP bridge is only available in the browser"))
      return
    }

    if (window.mcp) {
      resolve(window.mcp)
      return
    }

    let settled = false
    let pollTimer: ReturnType<typeof setInterval> | null = null
    let timeoutTimer: ReturnType<typeof setTimeout> | null = null

    const cleanup = () => {
      window.removeEventListener(READY_EVENT, onReady)
      if (pollTimer !== null) clearInterval(pollTimer)
      if (timeoutTimer !== null) clearTimeout(timeoutTimer)
    }

    const finish = () => {
      if (settled) return
      if (!window.mcp) return
      settled = true
      cleanup()
      resolve(window.mcp)
    }

    const onReady = () => finish()

    window.addEventListener(READY_EVENT, onReady)

    pollTimer = setInterval(finish, BRIDGE_POLL_INTERVAL_MS)

    timeoutTimer = setTimeout(() => {
      if (settled) return
      settled = true
      cleanup()
      reject(
        new Error(
          `MCP bridge did not become available within ${timeoutMs}ms`
        )
      )
    }, timeoutMs)
  })
}

export function createBridgeTransport(bridge: McpBridge): McpTransport {
  return {
    send: (line: string) => {
      bridge.send(line)
    },
    stop: () => {
      bridge.stop()
    },
    onMessage: (callback: (line: string) => void) => {
      const handler = (line: string) => callback(line)
      bridge.stdout.connect(handler)
      return () => bridge.stdout.disconnect(handler)
    },
    onStderr: (callback: (line: string) => void) => {
      const handler = (line: string) => callback(line)
      bridge.stderr.connect(handler)
      return () => bridge.stderr.disconnect(handler)
    },
    onExit: (callback: (code: number) => void) => {
      const handler = (code: number) => callback(code)
      bridge.exited.connect(handler)
      return () => bridge.exited.disconnect(handler)
    },
  }
}
