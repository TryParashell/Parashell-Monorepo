import type {
  McpCallToolResult,
  McpClientInfo,
  McpListToolsResult,
  McpTool,
  McpTransport,
} from "./types";

const PROTOCOL_VERSION = "2025-06-18";
const REQUEST_TIMEOUT_MS = 240000;

type JsonRpcId = number | string;

type JsonRpcRequest = {
  jsonrpc: "2.0";
  id: JsonRpcId;
  method: string;
  params?: unknown;
};

type JsonRpcNotification = {
  jsonrpc: "2.0";
  method: string;
  params?: unknown;
};

type JsonRpcError = {
  code: number;
  message: string;
  data?: unknown;
};

type JsonRpcResponse = {
  jsonrpc: "2.0";
  id: JsonRpcId;
  result?: unknown;
  error?: JsonRpcError;
};

type PendingRequest = {
  resolve: (value: unknown) => void;
  reject: (reason: Error) => void;
  timer: ReturnType<typeof setTimeout>;
};

function isJsonRpcResponse(value: unknown): value is JsonRpcResponse {
  if (typeof value !== "object" || value === null) return false;
  const record = value as Record<string, unknown>;
  return (
    record.jsonrpc === "2.0" &&
    (typeof record.id === "number" || typeof record.id === "string") &&
    ("result" in record || "error" in record)
  );
}

export type McpClientOptions = {
  clientInfo?: McpClientInfo;
  requestTimeoutMs?: number;
};

export class McpClient {
  private readonly transport: McpTransport;
  private readonly clientInfo: McpClientInfo;
  private readonly requestTimeoutMs: number;
  private readonly pending = new Map<JsonRpcId, PendingRequest>();
  private readonly unsubscribers: Array<() => void> = [];

  private nextId = 1;
  private buffer = "";
  private initialized = false;
  private closed = false;
  private serverCapabilities: Record<string, unknown> = {};

  constructor(transport: McpTransport, options: McpClientOptions = {}) {
    this.transport = transport;
    this.clientInfo = options.clientInfo ?? {
      name: "Parashell",
      version: "1.0.0",
    };
    this.requestTimeoutMs = options.requestTimeoutMs ?? REQUEST_TIMEOUT_MS;

    this.unsubscribers.push(
      this.transport.onMessage((line) => this.handleLine(line)),
    );
    this.unsubscribers.push(
      this.transport.onExit((code) => this.handleExit(code)),
    );
  }

  async initialize(): Promise<void> {
    if (this.initialized) return;

    const result = (await this.request("initialize", {
      protocolVersion: PROTOCOL_VERSION,
      capabilities: {
        tools: {},
      },
      clientInfo: this.clientInfo,
    })) as { capabilities?: Record<string, unknown> } | undefined;

    this.serverCapabilities = result?.capabilities ?? {};
    this.initialized = true;
    this.notify("notifications/initialized");
  }

  supportsTools(): boolean {
    return Object.prototype.hasOwnProperty.call(
      this.serverCapabilities,
      "tools",
    );
  }

  async listTools(): Promise<McpTool[]> {
    const tools: McpTool[] = [];
    let cursor: string | undefined;

    do {
      const result = (await this.request(
        "tools/list",
        cursor ? { cursor } : {},
      )) as McpListToolsResult | undefined;

      if (result?.tools?.length) {
        tools.push(...result.tools);
      }
      cursor = result?.nextCursor;
    } while (cursor);

    return tools;
  }

  async callTool(
    name: string,
    args: Record<string, unknown>,
    signal?: AbortSignal,
  ): Promise<McpCallToolResult> {
    const result = (await this.request(
      "tools/call",
      {
        name,
        arguments: args ?? {},
      },
      signal,
    )) as McpCallToolResult | undefined;

    return result ?? {};
  }

  close(): void {
    if (this.closed) return;
    this.closed = true;

    for (const unsubscribe of this.unsubscribers.splice(0)) {
      unsubscribe();
    }

    const error = new Error("MCP client closed");
    for (const [, pending] of this.pending) {
      clearTimeout(pending.timer);
      pending.reject(error);
    }
    this.pending.clear();

    this.transport.stop();
  }

  private request(
    method: string,
    params?: unknown,
    signal?: AbortSignal,
  ): Promise<unknown> {
    if (this.closed) {
      return Promise.reject(new Error("MCP client is closed"));
    }

    if (signal?.aborted) {
      return Promise.reject(new Error("Request aborted"));
    }

    const id = this.nextId++;
    const payload: JsonRpcRequest = {
      jsonrpc: "2.0",
      id,
      method,
      ...(params !== undefined ? { params } : {}),
    };

    return new Promise<unknown>((resolve, reject) => {
      const onAbort = () => {
        const pending = this.pending.get(id);
        if (!pending) return;
        clearTimeout(pending.timer);
        this.pending.delete(id);
        reject(new Error("Request aborted"));
      };

      const timer = setTimeout(() => {
        this.pending.delete(id);
        signal?.removeEventListener("abort", onAbort);
        reject(
          new Error(
            `MCP request "${method}" timed out after ${this.requestTimeoutMs}ms`,
          ),
        );
      }, this.requestTimeoutMs);

      this.pending.set(id, {
        resolve: (value) => {
          signal?.removeEventListener("abort", onAbort);
          resolve(value);
        },
        reject: (reason) => {
          signal?.removeEventListener("abort", onAbort);
          reject(reason);
        },
        timer,
      });

      signal?.addEventListener("abort", onAbort, { once: true });

      try {
        this.transport.send(JSON.stringify(payload));
      } catch (err) {
        const pending = this.pending.get(id);
        if (pending) {
          clearTimeout(pending.timer);
          this.pending.delete(id);
        }
        signal?.removeEventListener("abort", onAbort);
        reject(err instanceof Error ? err : new Error(String(err)));
      }
    });
  }

  private notify(method: string, params?: unknown): void {
    if (this.closed) return;
    const payload: JsonRpcNotification = {
      jsonrpc: "2.0",
      method,
      ...(params !== undefined ? { params } : {}),
    };
    try {
      this.transport.send(JSON.stringify(payload));
    } catch {
      return;
    }
  }

  private handleLine(line: string): void {
    this.buffer += line;
    let newlineIndex = this.buffer.indexOf("\n");

    while (newlineIndex !== -1) {
      const chunk = this.buffer.slice(0, newlineIndex);
      this.buffer = this.buffer.slice(newlineIndex + 1);
      this.dispatch(chunk);
      newlineIndex = this.buffer.indexOf("\n");
    }
  }

  private dispatch(raw: string): void {
    const text = raw.trim();
    if (!text) return;

    let parsed: unknown;
    try {
      parsed = JSON.parse(text);
    } catch {
      return;
    }

    const messages = Array.isArray(parsed) ? parsed : [parsed];
    for (const message of messages) {
      if (isJsonRpcResponse(message)) {
        this.resolveResponse(message);
      }
    }
  }

  private resolveResponse(response: JsonRpcResponse): void {
    const pending = this.pending.get(response.id);
    if (!pending) return;

    clearTimeout(pending.timer);
    this.pending.delete(response.id);

    if (response.error) {
      pending.reject(
        new Error(
          `MCP error ${response.error.code}: ${response.error.message}`,
        ),
      );
      return;
    }

    pending.resolve(response.result);
  }

  private handleExit(code: number): void {
    if (this.closed) return;
    this.closed = true;

    for (const unsubscribe of this.unsubscribers.splice(0)) {
      unsubscribe();
    }

    const error = new Error(`MCP process exited with code ${code}`);
    for (const [, pending] of this.pending) {
      clearTimeout(pending.timer);
      pending.reject(error);
    }
    this.pending.clear();
  }
}
