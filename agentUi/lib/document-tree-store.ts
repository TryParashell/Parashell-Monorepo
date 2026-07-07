import { create } from "zustand";

import { mcpConnection } from "@/lib/mcp/connection";
import type { McpCallToolResult, McpContent } from "@/lib/mcp/types";

export type DocumentObjectRef = {
  id: string;
  docName: string;
  name: string;
  label: string;
  typeId: string;
  category: string;
  kind: string;
  reference: string;
  searchText: string;
  visible: boolean;
  issues: string[];
  bodyName: string | null;
  bodyLabel: string | null;
  isTip: boolean;
};

export type DocumentNode = {
  name: string;
  label: string;
  reference: string;
  searchText: string;
  isActive: boolean;
  objectCount: number;
  objects: DocumentObjectRef[];
};

type DocumentTreeStatus = "idle" | "loading" | "ready" | "error";

type DocumentTreeStore = {
  documents: DocumentNode[];
  activeDocument: string | null;
  status: DocumentTreeStatus;
  error: string | null;
  lastLoadedAt: number | null;
  load: (options?: { force?: boolean }) => Promise<void>;
};

type WorldStateObject = {
  name?: unknown;
  label?: unknown;
  type_id?: unknown;
  category?: unknown;
  visible?: unknown;
  issues?: unknown;
};

type WorldStateFeatureNode = {
  name?: unknown;
};

type WorldStateBody = {
  name?: unknown;
  label?: unknown;
  tip?: unknown;
  feature_chain?: unknown;
  sketches_and_datums?: unknown;
};

type WorldStateDocument = {
  name?: unknown;
  label?: unknown;
  is_active?: unknown;
  object_count?: unknown;
  objects?: unknown;
  bodies?: unknown;
};

type WorldStatePayload = {
  active_document?: unknown;
  documents?: unknown;
};

const STALE_AFTER_MS = 4000;

const CATEGORY_RANK: Record<string, number> = {
  Body: 0,
  Assembly: 1,
  PartFeature: 2,
  PartDesignFeature: 3,
  Sketch: 4,
  Draft: 5,
  Arch: 6,
  TechDraw: 7,
  Spreadsheet: 8,
  Mesh: 9,
  Datum: 10,
  Other: 11,
};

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

function categoryFromTypeId(typeId: string): string {
  if (typeId.startsWith("PartDesign::Body")) return "Body";
  if (typeId.startsWith("Sketcher::SketchObject")) return "Sketch";
  if (typeId.startsWith("PartDesign::")) return "PartDesignFeature";
  if (typeId.startsWith("TechDraw::")) return "TechDraw";
  if (typeId.startsWith("Arch::") || typeId.startsWith("BIM::")) return "Arch";
  if (
    typeId.startsWith("Assembly::") ||
    typeId.startsWith("App::Link") ||
    typeId === "App::LinkGroup"
  ) {
    return "Assembly";
  }
  if (typeId.startsWith("Spreadsheet::")) return "Spreadsheet";
  if (typeId.startsWith("Mesh::")) return "Mesh";
  if (typeId.startsWith("Draft::") || typeId.startsWith("Part::Part2D")) {
    return "Draft";
  }
  if (typeId.startsWith("Part::")) return "PartFeature";
  if (
    typeId.includes("Plane") ||
    typeId.includes("Line") ||
    typeId.includes("Datum") ||
    typeId.includes("ShapeBinder")
  ) {
    return "Datum";
  }
  return "Other";
}

function kindFromCategory(category: string, typeId: string): string {
  switch (category) {
    case "Body":
      return "body";
    case "Sketch":
      return "sketch";
    case "PartDesignFeature":
    case "PartFeature":
      return "feature";
    case "Datum":
      return "datum";
    case "Assembly":
      return "assembly";
    case "Arch":
      return "arch";
    case "TechDraw":
      return "techdraw";
    case "Spreadsheet":
      return "spreadsheet";
    case "Mesh":
      return "mesh";
    case "Draft":
      return "draft";
    default:
      return deriveKind(typeId);
  }
}

function sanitizeReferenceSegment(value: string): string {
  const trimmed = value.trim();
  if (trimmed.length === 0) return value.trim();
  return /\s/.test(trimmed) ? `"${trimmed}"` : trimmed;
}

function asString(value: unknown, fallback = ""): string {
  return typeof value === "string" && value.length > 0 ? value : fallback;
}

function asIssueList(value: unknown): string[] {
  if (!Array.isArray(value)) return [];
  return value.filter((entry): entry is string => typeof entry === "string");
}

function featureNodeNames(value: unknown): string[] {
  if (!Array.isArray(value)) return [];
  const names: string[] = [];
  for (const entry of value) {
    if (typeof entry !== "object" || entry === null) continue;
    const name = (entry as WorldStateFeatureNode).name;
    if (typeof name === "string" && name.length > 0) names.push(name);
  }
  return names;
}

function buildObjectRef(
  docName: string,
  raw: WorldStateObject,
  membership: Map<string, { bodyName: string; bodyLabel: string }>,
  tipNames: Set<string>,
): DocumentObjectRef | null {
  const name = asString(raw.name);
  if (name.length === 0) return null;
  const label = asString(raw.label, name);
  const typeId = asString(raw.type_id);
  const category = asString(raw.category) || categoryFromTypeId(typeId);
  const kind = kindFromCategory(category, typeId);
  const reference = `${docName}::${sanitizeReferenceSegment(label)}`;
  const body = membership.get(name) ?? null;
  const searchText = [
    label,
    name,
    typeId,
    category,
    kind,
    body?.bodyLabel ?? "",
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
    category,
    kind,
    reference,
    searchText,
    visible: raw.visible === true,
    issues: asIssueList(raw.issues),
    bodyName: body?.bodyName ?? null,
    bodyLabel: body?.bodyLabel ?? null,
    isTip: tipNames.has(name),
  };
}

function buildDocumentNode(raw: WorldStateDocument): DocumentNode {
  const docName = asString(raw.name);
  const objectsRaw = Array.isArray(raw.objects) ? raw.objects : [];
  const bodiesRaw = Array.isArray(raw.bodies) ? raw.bodies : [];

  const objectByName = new Map<string, WorldStateObject>();
  for (const entry of objectsRaw) {
    if (typeof entry !== "object" || entry === null) continue;
    const candidate = entry as WorldStateObject;
    const name = asString(candidate.name);
    if (name.length > 0) objectByName.set(name, candidate);
  }

  const membership = new Map<string, { bodyName: string; bodyLabel: string }>();
  const tipNames = new Set<string>();
  const bodyOrder: string[][] = [];

  for (const bodyEntry of bodiesRaw) {
    if (typeof bodyEntry !== "object" || bodyEntry === null) continue;
    const body = bodyEntry as WorldStateBody;
    const bodyName = asString(body.name);
    if (bodyName.length === 0) continue;
    const bodyLabel = asString(body.label, bodyName);
    const tip = asString(body.tip);
    if (tip.length > 0) tipNames.add(tip);

    const childNames = [
      ...featureNodeNames(body.feature_chain),
      ...featureNodeNames(body.sketches_and_datums),
    ];
    for (const childName of childNames) {
      membership.set(childName, { bodyName, bodyLabel });
    }
    bodyOrder.push([bodyName, ...childNames]);
  }

  const refByName = new Map<string, DocumentObjectRef>();
  for (const [name, candidate] of objectByName) {
    const ref = buildObjectRef(docName, candidate, membership, tipNames);
    if (ref) refByName.set(name, ref);
  }

  const ordered: DocumentObjectRef[] = [];
  const seen = new Set<string>();
  for (const group of bodyOrder) {
    for (const name of group) {
      const ref = refByName.get(name);
      if (ref && !seen.has(name)) {
        seen.add(name);
        ordered.push(ref);
      }
    }
  }

  const remaining = [...refByName.values()].filter(
    (ref) => !seen.has(ref.name),
  );
  remaining.sort((a, b) => {
    const rankA = CATEGORY_RANK[a.category] ?? CATEGORY_RANK.Other;
    const rankB = CATEGORY_RANK[b.category] ?? CATEGORY_RANK.Other;
    if (rankA !== rankB) return rankA - rankB;
    return a.label.localeCompare(b.label);
  });
  ordered.push(...remaining);

  const objectCount =
    typeof raw.object_count === "number" ? raw.object_count : ordered.length;

  return {
    name: docName,
    label: asString(raw.label, docName),
    reference: sanitizeReferenceSegment(docName),
    searchText: docName.toLowerCase(),
    isActive: raw.is_active === true,
    objectCount,
    objects: ordered,
  };
}

async function fetchWorldState(): Promise<{
  documents: DocumentNode[];
  activeDocument: string | null;
}> {
  const result = await mcpConnection.callTool("get_world_state", {
    include_geometry: false,
    include_feature_tree: true,
    no_vp: true,
  });
  if (result.isError) {
    throw new Error(
      errorTextFromResult(result) ?? "Failed to read Parashell world state",
    );
  }
  const parsed = firstJsonContent(result);
  if (typeof parsed !== "object" || parsed === null) {
    return { documents: [], activeDocument: null };
  }
  const payload = parsed as WorldStatePayload;
  const docsRaw = Array.isArray(payload.documents) ? payload.documents : [];
  const documents: DocumentNode[] = [];
  for (const entry of docsRaw) {
    if (typeof entry !== "object" || entry === null) continue;
    const node = buildDocumentNode(entry as WorldStateDocument);
    if (node.name.length > 0) documents.push(node);
  }
  const activeDocument = asString(payload.active_document) || null;
  documents.sort((a, b) => {
    if (a.isActive !== b.isActive) return a.isActive ? -1 : 1;
    return a.label.localeCompare(b.label);
  });
  return { documents, activeDocument };
}

export const useDocumentTreeStore = create<DocumentTreeStore>((set, get) => ({
  documents: [],
  activeDocument: null,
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
      const { documents, activeDocument } = await fetchWorldState();
      set({
        documents,
        activeDocument,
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
