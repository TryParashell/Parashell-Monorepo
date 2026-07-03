export type QtSignal<TArgs extends unknown[] = unknown[]> = {
  connect: (callback: (...args: TArgs) => void) => void
  disconnect: (callback: (...args: TArgs) => void) => void
}

export type McpBridge = {
  send: (payload: string) => void
  stop: () => void
  stdout: QtSignal<[string]>
  stderr: QtSignal<[string]>
  exited: QtSignal<[number]>
  ready: QtSignal<[]>
}

export type McpTransport = {
  send: (line: string) => void
  stop: () => void
  onMessage: (callback: (line: string) => void) => () => void
  onStderr: (callback: (line: string) => void) => () => void
  onExit: (callback: (code: number) => void) => () => void
}

export type McpClientInfo = {
  name: string
  version: string
}

export type McpTool = {
  name: string
  title?: string
  description?: string
  inputSchema?: Record<string, unknown>
}

export type McpTextContent = {
  type: "text"
  text: string
}

export type McpImageContent = {
  type: "image"
  data: string
  mimeType: string
}

export type McpAudioContent = {
  type: "audio"
  data: string
  mimeType: string
}

export type McpResourceContent = {
  type: "resource"
  resource: {
    uri?: string
    mimeType?: string
    text?: string
    blob?: string
  }
}

export type McpContent =
  | McpTextContent
  | McpImageContent
  | McpAudioContent
  | McpResourceContent
  | { type: string; [key: string]: unknown }

export type McpCallToolResult = {
  content?: McpContent[]
  structuredContent?: unknown
  isError?: boolean
}

export type McpListToolsResult = {
  tools?: McpTool[]
  nextCursor?: string
}

declare global {
  interface Window {
    mcp?: McpBridge
  }
}
