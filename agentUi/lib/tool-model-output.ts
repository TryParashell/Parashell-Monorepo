import { jsonSchema, type ToolSet, type UIMessage } from "ai";

import { genericEnvelopeToModelOutput } from "@/lib/model-content-envelope";

type UiPart = Record<string, unknown> & { type?: string; state?: string };

function isToolPart(part: UiPart): boolean {
  return part.type === "dynamic-tool" || part.type?.startsWith("tool-") === true;
}

function getToolName(part: UiPart): string | null {
  if (typeof part.toolName === "string") return part.toolName;
  if (typeof part.type === "string" && part.type.startsWith("tool-")) {
    return part.type.slice("tool-".length);
  }
  return null;
}

export function buildToolModelOutputConverters(messages: UIMessage[]) {
  const entries = new Map<string, ToolSet[string]>();
  for (const message of messages) {
    const parts = Array.isArray(message.parts) ? message.parts : [];
    for (const rawPart of parts) {
      if (!rawPart || typeof rawPart !== "object") continue;
      const part = rawPart as UiPart;
      if (!isToolPart(part) || part.state !== "output-available") continue;
      const toolName = getToolName(part);
      if (toolName) {
        entries.set(toolName, {
          inputSchema: jsonSchema({ type: "object", properties: {} }),
          toModelOutput: genericEnvelopeToModelOutput,
        } as ToolSet[string]);
      }
    }
  }
  return entries.size > 0 ? (Object.fromEntries(entries) as ToolSet) : undefined;
}
