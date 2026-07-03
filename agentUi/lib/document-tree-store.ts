import { create } from "zustand";

import { mcpConnection } from "@/lib/mcp/connection";
import type { McpCallToolResult, McpContent } from "@/lib/mcp/types";

export type DocumentObjectRef = {
  id: string;
  docName: string;
  name: string;
  label: string;
  typeId: string;
  kind: string;
  reference: string;
  searchText: string;
};

export type DocumentNode = {
  name: string;
  label: string;
  reference: string;
  searchText: string;
  objects: DocumentObjectRef[];
};

type DocumentTreeStatus = "idle" | "loading" | "ready" | "error";

type DocumentTreeStore = {
  documents: DocumentNode[];
  status: DocumentTreeStatus;
  error: string | null;
  lastLoadedAt: number | null;
  load: (options?: { force?: boolean }) => Promise<void>;
};

type SerializedObject = {
  Name?: unknown;
  Label?: unknown;
  TypeId?: unknown;
};

const STALE_AFTER_MS = 4000;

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

function errorTextFromResult(result: McpCallToolResult): string | null {
  const content: McpContent[] = Array.isArray(result.content)
    ? result.content
    : [];
  for (const item of content) {
    if (item.type === "text" && typeof item.text === "string") {
      return item.text;
    }
  }
  return null;
}

export function deriveKind(typeId: string): string {
  if (typeId.startsWith("Sketcher::")) return "sketch";
  const segment = typeId.includes("::")
    ? typeId.slice(typeId.lastIndexOf("::") + 2)
    : typeId;
  const cleaned = segment.replace(/(Object|Feature|Document)$/g, "");
  const normalized = (cleaned || segment).trim();
  return normalized.length > 0 ? normalized.toLowerCase() : "object";
}

function sanitizeReferenceSegment(value: string): string {
  const trimmed = value.trim();
  if (trimmed.length === 0) return value.trim();
  return /\s/.test(trimmed) ? `"${trimmed}"` : trimmed;
}

function buildObjectRef(
  docName: string,
  raw: SerializedObject,
): DocumentObjectRef | null {
  const name = typeof raw.Name === "string" ? raw.Name : "";
  if (name.length === 0) return null;
  const label =
    typeof raw.Label === "string" && raw.Label.length > 0 ? raw.Label : name;
  const typeId = typeof raw.TypeId === "string" ? raw.TypeId : "";
  const kind = deriveKind(typeId);
  const referenceTarget = sanitizeReferenceSegment(label);
  const reference = `${docName}::${referenceTarget}`;
  const searchText = [
    label,
    name,
    typeId,
    kind,
    `${kind}::${label}`,
    `${kind}::${name}`,
    `${docName}::${label}`,
    `${docName}::${name}`,
  ]
    .join(" ")
    .toLowerCase();
  return {
    id: `${docName}::${name}`,
    docName,
    name,
    label,
    typeId,
    kind,
    reference,
    searchText,
  };
}

async function fetchDocumentNames(): Promise<string[]> {
  const result = await mcpConnection.callTool("list_documents", {});
  if (result.isError) {
    throw new Error(errorTextFromResult(result) ?? "Failed to list documents");
  }
  const parsed = firstJsonContent(result);
  if (!Array.isArray(parsed)) return [];
  return parsed.filter(
    (entry): entry is string => typeof entry === "string" && entry.length > 0,
  );
}

async function fetchDocumentObjects(
  docName: string,
): Promise<DocumentObjectRef[]> {
  const result = await mcpConnection.callTool("get_objects", {
    doc_name: docName,
  });
  if (result.isError) {
    throw new Error(
      errorTextFromResult(result) ?? `Failed to read objects for ${docName}`,
    );
  }
  const parsed = firstJsonContent(result);
  if (!Array.isArray(parsed)) return [];
  const refs: DocumentObjectRef[] = [];
  const seen = new Set<string>();
  for (const entry of parsed) {
    if (typeof entry !== "object" || entry === null) continue;
    const ref = buildObjectRef(docName, entry as SerializedObject);
    if (!ref || seen.has(ref.id)) continue;
    seen.add(ref.id);
    refs.push(ref);
  }
  refs.sort((a, b) => a.label.localeCompare(b.label));
  return refs;
}

function buildDocumentNode(
  docName: string,
  objects: DocumentObjectRef[],
): DocumentNode {
  const reference = sanitizeReferenceSegment(docName);
  return {
    name: docName,
    label: docName,
    reference,
    searchText: docName.toLowerCase(),
    objects,
  };
}

export const useDocumentTreeStore = create<DocumentTreeStore>((set, get) => ({
  documents: [],
  status: "idle",
  error: null,
  lastLoadedAt: null,

  load: async (options) => {
    const { status, lastLoadedAt } = get();
    if (status === "loading") return;
    if (
      !options?.force &&
      status === "ready" &&
      lastLoadedAt !== null &&
      Date.now() - lastLoadedAt < STALE_AFTER_MS
    ) {
      return;
    }

    set({ status: "loading", error: null });

    try {
      const docNames = await fetchDocumentNames();
      const objectsByDoc = await Promise.all(
        docNames.map((docName) => fetchDocumentObjects(docName)),
      );
      const documents = docNames.map((docName, index) =>
        buildDocumentNode(docName, objectsByDoc[index]),
      );

      set({
        documents,
        status: "ready",
        error: null,
        lastLoadedAt: Date.now(),
      });
    } catch (err) {
      set({
        status: "error",
        error: err instanceof Error ? err.message : String(err),
      });
    }
  },
}));
