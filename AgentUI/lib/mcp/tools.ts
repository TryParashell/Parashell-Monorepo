import type { Tool } from "@assistant-ui/react"

import type { McpClient } from "./client"
import type {
  McpCallToolResult,
  McpContent,
  McpTool,
} from "./types"

type ModelContentPart =
  | { type: "text"; text: string }
  | { type: "file"; data: string; mediaType: string; filename?: string }

function emptyObjectSchema(): Record<string, unknown> {
  return { type: "object", properties: {} }
}

function normalizeSchema(
  schema: Record<string, unknown> | undefined
): Record<string, unknown> {
  if (!schema || typeof schema !== "object") {
    return emptyObjectSchema()
  }
  if (schema.type !== "object") {
    return { ...schema, type: "object" }
  }
  if (!("properties" in schema) || typeof schema.properties !== "object") {
    return { ...schema, properties: {} }
  }
  return schema
}

function contentToModelParts(content: McpContent[]): ModelContentPart[] {
  const parts: ModelContentPart[] = []

  for (const item of content) {
    if (item.type === "text" && typeof item.text === "string") {
      parts.push({ type: "text", text: item.text })
      continue
    }

    if (
      (item.type === "image" || item.type === "audio") &&
      typeof item.data === "string" &&
      typeof item.mimeType === "string"
    ) {
      parts.push({
        type: "file",
        data: item.data,
        mediaType: item.mimeType,
      })
      continue
    }

    if (item.type === "resource" && typeof item.resource === "object") {
      const resource = item.resource as Record<string, unknown>
      if (typeof resource.text === "string") {
        parts.push({ type: "text", text: resource.text })
        continue
      }
      if (
        typeof resource.blob === "string" &&
        typeof resource.mimeType === "string"
      ) {
        parts.push({
          type: "file",
          data: resource.blob,
          mediaType: resource.mimeType,
          ...(typeof resource.uri === "string"
            ? { filename: resource.uri }
            : {}),
        })
        continue
      }
    }

    parts.push({ type: "text", text: JSON.stringify(item) })
  }

  return parts
}

function resultToModelParts(result: McpCallToolResult): ModelContentPart[] {
  if (Array.isArray(result.content) && result.content.length > 0) {
    const parts = contentToModelParts(result.content)
    if (parts.length > 0) return parts
  }

  if (result.structuredContent !== undefined) {
    return [{ type: "text", text: JSON.stringify(result.structuredContent) }]
  }

  return [{ type: "text", text: "" }]
}

export function mcpToolToFrontendTool(
  client: McpClient,
  tool: McpTool
): Tool {
  return {
    type: "frontend",
    description: tool.description ?? tool.title ?? tool.name,
    parameters: normalizeSchema(tool.inputSchema),
    execute: async (
      args: Record<string, unknown>,
      context: { abortSignal: AbortSignal }
    ) => {
      const result = await client.callTool(
        tool.name,
        args ?? {},
        context.abortSignal
      )

      if (result.isError) {
        const parts = resultToModelParts(result)
        const message = parts
          .filter((part) => part.type === "text")
          .map((part) => (part as { text: string }).text)
          .join("\n")
          .trim()
        throw new Error(message || `Tool "${tool.name}" failed`)
      }

      return result
    },
    toModelOutput: ({ output }: { output: unknown }) => {
      return resultToModelParts(output as McpCallToolResult)
    },
  } as Tool
}

export function buildToolMap(
  client: McpClient,
  tools: McpTool[]
): Record<string, Tool> {
  const map: Record<string, Tool> = {}
  for (const tool of tools) {
    if (!tool.name) continue
    map[tool.name] = mcpToolToFrontendTool(client, tool)
  }
  return map
}
