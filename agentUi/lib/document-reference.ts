import type {
  Unstable_DirectiveFormatter,
  Unstable_DirectiveSegment,
  Unstable_Mention,
  Unstable_TriggerItem,
} from "@assistant-ui/react";

import type { DocumentNode } from "@/lib/document-tree-store";

const SEGMENT = String.raw`(?:"[^"\n]*"|[^\s@:][^\s@]*)`;
const REFERENCE_RE = new RegExp(`@(?:${SEGMENT})(?:::(?:${SEGMENT}))?`, "gu");

export function referenceFromItem(item: Unstable_TriggerItem): string {
  const metadata = item.metadata;
  if (metadata && typeof metadata === "object") {
    const reference = (metadata as Record<string, unknown>).reference;
    if (typeof reference === "string" && reference.length > 0) {
      return reference;
    }
  }
  return item.label;
}

export const documentReferenceFormatter: Unstable_DirectiveFormatter = {
  serialize(item) {
    return `@${referenceFromItem(item)}`;
  },
  parse(text) {
    const segments: Unstable_DirectiveSegment[] = [];
    let lastIndex = 0;
    for (const match of text.matchAll(REFERENCE_RE)) {
      const index = match.index ?? 0;
      if (index > lastIndex) {
        segments.push({ kind: "text", text: text.slice(lastIndex, index) });
      }
      const token = match[0];
      segments.push({
        kind: "mention",
        type: "reference",
        label: token.slice(1),
        id: token,
      });
      lastIndex = index + token.length;
    }
    if (lastIndex < text.length) {
      segments.push({ kind: "text", text: text.slice(lastIndex) });
    }
    return segments;
  },
};

export function buildDocumentMentionItems(
  documents: readonly DocumentNode[],
): Unstable_Mention[] {
  const items: Unstable_Mention[] = [];
  for (const doc of documents) {
    items.push({
      id: `document::${doc.name}`,
      type: "document",
      label: doc.label,
      description: `${doc.searchText} document part${doc.isActive ? " active" : ""}`,
      metadata: {
        reference: doc.reference,
        kind: "document",
        doc: doc.name,
        active: doc.isActive ? "true" : "",
      },
    });
    for (const object of doc.objects) {
      items.push({
        id: object.id,
        type: object.kind,
        label: object.label,
        description: object.searchText,
        metadata: {
          reference: object.reference,
          kind: object.kind,
          category: object.category,
          doc: object.docName,
          name: object.name,
          typeId: object.typeId,
          body: object.bodyLabel ?? "",
          tip: object.isTip ? "true" : "",
        },
      });
    }
  }
  return items;
}

export function mentionMetaString(
  item: Unstable_TriggerItem,
  key: string,
): string | null {
  const metadata = item.metadata;
  if (metadata && typeof metadata === "object") {
    const value = (metadata as Record<string, unknown>)[key];
    if (typeof value === "string" && value.length > 0) return value;
  }
  return null;
}
