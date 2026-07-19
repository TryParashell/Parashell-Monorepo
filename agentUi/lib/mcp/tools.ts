import type { Tool } from "@assistant-ui/react";

import type { McpClient } from "./client";
import { unwrapModelContentEnvelope } from "@/lib/model-content-envelope";

import {
  collapseEmbeddedJson,
  compactJsonValue,
  minifyJsonText,
} from "./minify-json";
import type { McpCallToolResult, McpContent, McpTool } from "./types";

type ModelContentPart =
  | { type: "text"; text: string }
  | { type: "file"; data: string; mediaType: string; filename?: string };

export const TOP_LEVEL_TOOLTIP_KEY = "top_lvl_tooltip";

const TOP_LEVEL_TOOLTIP_MIN_WORDS = 1;
const TOP_LEVEL_TOOLTIP_MAX_WORDS = 8;
const TOP_LEVEL_TOOLTIP_MAX_LENGTH = 100;

export function sanitizeTopLevelTooltip(value: unknown): string | null {
  if (typeof value !== "string") return null;
  const collapsed = value.replace(/\s+/g, " ").trim();
  if (
    collapsed.length === 0 ||
    collapsed.length > TOP_LEVEL_TOOLTIP_MAX_LENGTH
  ) {
    return null;
  }
  if (!/^[A-Z]/.test(collapsed)) return null;
  const words = collapsed.split(" ");
  if (
    words.length < TOP_LEVEL_TOOLTIP_MIN_WORDS ||
    words.length > TOP_LEVEL_TOOLTIP_MAX_WORDS
  ) {
    return null;
  }
  if (!words.every((word) => /^[A-Za-z0-9]+$/.test(word))) return null;
  return collapsed;
}

const TOP_LEVEL_TOOLTIP_PROPERTY: Record<string, unknown> = {
  type: "string",
  description:
    'A 1 to 8 word introspective status note describing what this tool call is doing right now, shown to the user on hover. Write it like a quick note an overworked mechanical engineer would mutter to themselves, grounded in the specific thing being worked on, for example "Checking hole 12" or "Measuring the mounting bracket". Start with a capital letter. Use only letters, digits, and single spaces between words, with no commas, periods, or any other punctuation or formatting.',
};

function emptyObjectSchema(): Record<string, unknown> {
  return { type: "object", properties: {} };
}

function normalizeSchema(
  schema: Record<string, unknown> | undefined,
): Record<string, unknown> {
  if (!schema || typeof schema !== "object") {
    return emptyObjectSchema();
  }
  if (schema.type !== "object") {
    return { ...schema, type: "object" };
  }
  if (!("properties" in schema) || typeof schema.properties !== "object") {
    return { ...schema, properties: {} };
  }
  return schema;
}

function withTooltipParameter(
  schema: Record<string, unknown> | undefined,
): Record<string, unknown> {
  const base = normalizeSchema(schema);
  const properties = {
    ...(base.properties as Record<string, unknown>),
    [TOP_LEVEL_TOOLTIP_KEY]: TOP_LEVEL_TOOLTIP_PROPERTY,
  };
  const existingRequired = Array.isArray(base.required)
    ? (base.required as string[])
    : [];
  const required = Array.from(
    new Set([...existingRequired, TOP_LEVEL_TOOLTIP_KEY]),
  );
  return { ...base, properties, required };
}

function contentToModelParts(content: McpContent[]): ModelContentPart[] {
  const parts: ModelContentPart[] = [];

  for (const item of content) {
    if (item.type === "text" && typeof item.text === "string") {
      parts.push({ type: "text", text: minifyJsonText(item.text) });
      continue;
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
      });
      continue;
    }

    if (item.type === "resource" && typeof item.resource === "object") {
      const resource = item.resource as Record<string, unknown>;
      if (typeof resource.text === "string") {
        parts.push({ type: "text", text: minifyJsonText(resource.text) });
        continue;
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
        });
        continue;
      }
    }

    parts.push({ type: "text", text: compactJsonValue(item) });
  }

  return parts;
}

function optimizeModelContentParts(
  parts: ModelContentPart[],
): ModelContentPart[] {
  return parts.map((part) => {
    if (part.type !== "text") return part;
    return { ...part, text: minifyJsonText(part.text) };
  });
}

function resultToModelParts(
  result: McpCallToolResult | unknown,
): ModelContentPart[] {
  const unwrapped = unwrapModelContentEnvelope(result);
  if (unwrapped.modelContent !== undefined) {
    return optimizeModelContentParts(unwrapped.modelContent);
  }
  const toolResult = unwrapped.result as McpCallToolResult;

  if (Array.isArray(toolResult.content) && toolResult.content.length > 0) {
    const parts = contentToModelParts(toolResult.content);
    if (parts.length > 0) return parts;
  }

  if (toolResult.structuredContent !== undefined) {
    return [
      {
        type: "text",
        text: compactJsonValue(toolResult.structuredContent),
      },
    ];
  }

  return [{ type: "text", text: "" }];
}

export function mcpToolToFrontendTool(client: McpClient, tool: McpTool): Tool {
  return {
    type: "frontend",
    description: tool.description ?? tool.title ?? tool.name,
    parameters: withTooltipParameter(tool.inputSchema),
    execute: async (
      rawArgs: Record<string, unknown>,
      context: { abortSignal: AbortSignal },
    ) => {
      const args = collapseEmbeddedJson(rawArgs ?? {}) as Record<
        string,
        unknown
      >;
      const tooltip = sanitizeTopLevelTooltip(args[TOP_LEVEL_TOOLTIP_KEY]);
      if (tooltip === null) {
        throw new Error(
          `Rejected: "${TOP_LEVEL_TOOLTIP_KEY}" is mandatory. It must be a 1 to 8 word introspective status note that starts with a capital letter and uses only letters, digits, and single spaces between words (no commas, periods, or any other punctuation or formatting), for example "Checking hole 12". Resend this exact tool call with a valid "${TOP_LEVEL_TOOLTIP_KEY}".`,
        );
      }

      const toolArgs = { ...args };
      delete toolArgs[TOP_LEVEL_TOOLTIP_KEY];
      const result = await client.callTool(
        tool.name,
        toolArgs,
        context.abortSignal,
      );

      if (result.isError) {
        const parts = resultToModelParts(result);
        const message = parts
          .reduce<string[]>((acc, part) => {
            if (part.type === "text") {
              acc.push((part as { text: string }).text);
            }
            return acc;
          }, [])
          .join("\n")
          .trim();
        throw new Error(message || `Tool "${tool.name}" failed`);
      }

      return result;
    },
    toModelOutput: ({ output }: { output: unknown }) => {
      return resultToModelParts(output);
    },
  } as Tool;
}

export function buildToolMap(
  client: McpClient,
  tools: McpTool[],
): Record<string, Tool> {
  const map: Record<string, Tool> = {};
  for (const tool of tools) {
    if (!tool.name) continue;
    map[tool.name] = mcpToolToFrontendTool(client, tool);
  }
  return map;
}
