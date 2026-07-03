import { create } from "zustand";

import { mcpConnection } from "@/lib/mcp/connection";
import type { McpCallToolResult, McpContent } from "@/lib/mcp/types";

export type SelectionEntry = {
  document: string;
  name: string;
  label: string;
  typeId: string;
  subElements: string[];
};

type SelectionStatus = "idle" | "loading" | "ready" | "error";

type SelectionStore = {
  entries: SelectionEntry[];
  status: SelectionStatus;
  error: string | null;
  signature: string;
  refresh: () => Promise<void>;
};

type RawSelectionEntry = {
  Document?: unknown;
  Name?: unknown;
  Label?: unknown;
  TypeId?: unknown;
  SubElements?: unknown;
};

type RawSelectionResponse = {
  success?: unknown;
  error?: unknown;
  selection?: unknown;
};

let inFlight = false;

function firstJsonContent(result: McpCallToolResult): unknown {
  const content: McpContent[] = Array.isArray(result.content)
    ? result.content
    : [];
  for (const item of content) {
    if (item.type === "text" && typeof item.text === "string") {
      try {
        return JSON.parse(item.text);
      } catch {
        continue;
      }
    }
  }
  if (result.structuredContent !== undefined) {
    return result.structuredContent;
  }
  return null;
}

function toEntry(raw: RawSelectionEntry): SelectionEntry | null {
  const name = typeof raw.Name === "string" ? raw.Name : "";
  const document = typeof raw.Document === "string" ? raw.Document : "";
  if (name.length === 0 && document.length === 0) return null;
  const label =
    typeof raw.Label === "string" && raw.Label.length > 0 ? raw.Label : name;
  const typeId = typeof raw.TypeId === "string" ? raw.TypeId : "";
  const subElements = Array.isArray(raw.SubElements)
    ? raw.SubElements.filter(
        (value): value is string =>
          typeof value === "string" && value.length > 0,
      )
    : [];
  return { document, name, label, typeId, subElements };
}

function parseEntries(parsed: unknown): SelectionEntry[] {
  const response = (parsed ?? {}) as RawSelectionResponse;
  const list = Array.isArray(response.selection) ? response.selection : [];
  const entries: SelectionEntry[] = [];
  for (const raw of list) {
    if (typeof raw !== "object" || raw === null) continue;
    const entry = toEntry(raw as RawSelectionEntry);
    if (entry) entries.push(entry);
  }
  return entries;
}

function signatureOf(entries: SelectionEntry[]): string {
  return entries
    .map(
      (entry) =>
        `${entry.document}::${entry.name}:${entry.subElements.join(",")}`,
    )
    .join("|");
}

export const useSelectionStore = create<SelectionStore>((set, get) => ({
  entries: [],
  status: "idle",
  error: null,
  signature: "",

  refresh: async () => {
    if (inFlight) return;
    inFlight = true;
    try {
      const result = await mcpConnection.callTool("get_selection", {});
      const parsed = firstJsonContent(result);
      const entries = parseEntries(parsed);
      const signature = signatureOf(entries);
      const current = get();
      if (current.signature === signature && current.status === "ready") {
        return;
      }
      set({ entries, signature, status: "ready", error: null });
    } catch (err) {
      const message = err instanceof Error ? err.message : String(err);
      if (get().status !== "error" || get().error !== message) {
        set({ status: "error", error: message });
      }
    } finally {
      inFlight = false;
    }
  },
}));
