import type {
  ModelContext,
  ModelContextProvider,
  Tool,
} from "@assistant-ui/react"

type Unsubscribe = () => void

export class McpModelContextProvider implements ModelContextProvider {
  private tools: Record<string, Tool> = {}
  private readonly subscribers = new Set<() => void>()

  getModelContext(): ModelContext {
    return {
      tools: this.tools,
    }
  }

  subscribe(callback: () => void): Unsubscribe {
    this.subscribers.add(callback)
    return () => {
      this.subscribers.delete(callback)
    }
  }

  setTools(tools: Record<string, Tool>): void {
    this.tools = tools
    this.notify()
  }

  clear(): void {
    if (Object.keys(this.tools).length === 0) return
    this.tools = {}
    this.notify()
  }

  private notify(): void {
    for (const subscriber of this.subscribers) {
      subscriber()
    }
  }
}
