import { McpClient } from "./client";
import { createBridgeTransport, waitForBridge } from "./transport";
import type { McpCallToolResult } from "./types";

export type McpConnectionStatus =
  | "idle"
  | "waiting"
  | "connecting"
  | "ready"
  | "error";

export type McpConnectionState = {
  status: McpConnectionStatus;
  error: string | null;
};

type Listener = (state: McpConnectionState) => void;

class McpConnectionManager {
  private client: McpClient | null = null;
  private clientPromise: Promise<McpClient> | null = null;
  private exitUnsub: (() => void) | null = null;
  private state: McpConnectionState = { status: "idle", error: null };
  private readonly listeners = new Set<Listener>();

  getState(): McpConnectionState {
    return this.state;
  }

  subscribe(listener: Listener): () => void {
    this.listeners.add(listener);
    listener(this.state);
    return () => {
      this.listeners.delete(listener);
    };
  }

  getClient(): Promise<McpClient> {
    if (this.client) return Promise.resolve(this.client);
    if (this.clientPromise) return this.clientPromise;
    this.clientPromise = this.connect();
    return this.clientPromise;
  }

  async callTool(
    name: string,
    args: Record<string, unknown>,
    signal?: AbortSignal,
  ): Promise<McpCallToolResult> {
    const client = await this.getClient();
    try {
      return await client.callTool(name, args, signal);
    } catch (err) {
      const message = err instanceof Error ? err.message : String(err);
      if (this.isDisconnectError(message)) {
        this.handleDisconnect(message);
      }
      throw err;
    }
  }

  retry(): Promise<McpClient> {
    this.teardown();
    this.setState({ status: "idle", error: null });
    return this.getClient();
  }

  private async connect(): Promise<McpClient> {
    this.setState({ status: "waiting", error: null });
    try {
      const bridge = await waitForBridge();
      const transport = createBridgeTransport(bridge);
      const client = new McpClient(transport);
      this.exitUnsub = transport.onExit(() =>
        this.handleDisconnect("MCP bridge process exited"),
      );

      this.setState({ status: "connecting", error: null });
      await client.initialize();

      this.client = client;
      this.setState({ status: "ready", error: null });
      return client;
    } catch (err) {
      const message = err instanceof Error ? err.message : String(err);
      this.teardown();
      this.setState({ status: "error", error: message });
      throw err;
    }
  }

  private isDisconnectError(message: string): boolean {
    return (
      message.includes("client is closed") ||
      message.includes("client closed") ||
      message.includes("process exited")
    );
  }

  private handleDisconnect(message: string): void {
    if (this.state.status === "error" && this.client === null) return;
    this.teardown();
    this.setState({ status: "error", error: message });
  }

  private teardown(): void {
    if (this.exitUnsub) {
      this.exitUnsub();
      this.exitUnsub = null;
    }
    if (this.client) {
      this.client.close();
      this.client = null;
    }
    this.clientPromise = null;
  }

  private setState(next: McpConnectionState): void {
    this.state = next;
    for (const listener of this.listeners) {
      listener(next);
    }
  }
}

export const mcpConnection = new McpConnectionManager();
