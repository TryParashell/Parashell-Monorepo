"use client";

import * as React from "react";
import {
  ComposerPrimitive,
  unstable_useMentionAdapter,
  unstable_useTriggerPopoverScopeContextOptional,
  type Unstable_IconComponent,
  type Unstable_TriggerItem,
} from "@assistant-ui/react";
import { Cube } from "@phosphor-icons/react/dist/csr/Cube";
import { Compass } from "@phosphor-icons/react/dist/csr/Compass";
import { File } from "@phosphor-icons/react/dist/csr/File";
import { Stack } from "@phosphor-icons/react/dist/csr/Stack";
import { Warning } from "@phosphor-icons/react/dist/csr/Warning";

import { ScrollArea } from "@/components/ui/scroll-area";
import { Skeleton } from "@/components/ui/skeleton";
import { useDocumentTreeStore } from "@/lib/document-tree-store";
import {
  buildDocumentMentionItems,
  documentReferenceFormatter,
  mentionMetaString,
} from "@/lib/document-reference";
import { cn } from "@/lib/utils";

const KIND_ICONS: Record<string, Unstable_IconComponent> = {
  document: Stack,
  sketch: Compass,
};

function iconForKind(kind: string | null): Unstable_IconComponent {
  if (kind && KIND_ICONS[kind]) return KIND_ICONS[kind];
  return Cube;
}

function MentionItemIcon({
  kind,
  className,
}: {
  kind: string | null;
  className?: string;
}) {
  const Icon = iconForKind(kind);
  return <Icon className={className} />;
}

function DocumentHeaderRow({
  item,
  index,
}: {
  item: Unstable_TriggerItem;
  index: number;
}) {
  const scope = unstable_useTriggerPopoverScopeContextOptional();
  return (
    <ComposerPrimitive.Unstable_TriggerPopoverItem
      item={item}
      index={index}
      onPointerMove={() => scope?.highlightIndex(index)}
      className={cn(
        "flex w-full cursor-pointer items-center gap-2 rounded-md px-2 py-1.5 text-left outline-none",
        "data-[highlighted]:bg-accent data-[highlighted]:text-accent-foreground",
      )}
    >
      <File
        className="size-4 shrink-0 text-muted-foreground"
        weight="duotone"
      />
      <span className="min-w-0 flex-1 truncate text-sm font-medium text-foreground">
        {item.label}
      </span>
      <span className="shrink-0 text-[10px] tracking-wide text-muted-foreground uppercase">
        document
      </span>
    </ComposerPrimitive.Unstable_TriggerPopoverItem>
  );
}

function MentionObjectRow({
  item,
  index,
}: {
  item: Unstable_TriggerItem;
  index: number;
}) {
  const scope = unstable_useTriggerPopoverScopeContextOptional();
  const kind = mentionMetaString(item, "kind");
  const doc = mentionMetaString(item, "doc");
  const reference = mentionMetaString(item, "reference") ?? item.label;
  return (
    <ComposerPrimitive.Unstable_TriggerPopoverItem
      item={item}
      index={index}
      onPointerMove={() => scope?.highlightIndex(index)}
      className={cn(
        "flex w-full cursor-pointer items-center gap-2 rounded-md px-2 py-1.5 text-left outline-none",
        "data-[highlighted]:bg-accent data-[highlighted]:text-accent-foreground",
      )}
    >
      <MentionItemIcon
        kind={kind}
        className="size-4 shrink-0 text-muted-foreground"
      />
      <span className="flex min-w-0 flex-1 flex-col">
        <span className="truncate text-sm text-foreground">{item.label}</span>
        <span className="truncate text-xs text-muted-foreground">
          {kind ?? "object"}
          {doc ? ` \u00b7 ${doc}` : ""}
        </span>
      </span>
      <span className="shrink-0 truncate font-mono text-[11px] text-muted-foreground/70">
        @{reference}
      </span>
    </ComposerPrimitive.Unstable_TriggerPopoverItem>
  );
}

function MentionRow({
  item,
  index,
}: {
  item: Unstable_TriggerItem;
  index: number;
}) {
  if (item.type === "document") {
    return <DocumentHeaderRow item={item} index={index} />;
  }
  return <MentionObjectRow item={item} index={index} />;
}

function MentionLoadingState() {
  return (
    <div className="flex flex-col gap-2 px-2 py-2">
      {[0, 1, 2].map((row) => (
        <div key={row} className="flex items-center gap-2">
          <Skeleton className="size-4 rounded" />
          <Skeleton className="h-3.5 flex-1 rounded" />
        </div>
      ))}
    </div>
  );
}

function MentionMessageState({
  icon,
  title,
  detail,
}: {
  icon?: React.ReactNode;
  title: string;
  detail?: string;
}) {
  return (
    <div className="flex flex-col items-center gap-1 px-4 py-6 text-center">
      {icon}
      <span className="text-sm text-foreground">{title}</span>
      {detail ? (
        <span className="text-xs text-muted-foreground">{detail}</span>
      ) : null}
    </div>
  );
}

function MentionPanelBody() {
  const scope = unstable_useTriggerPopoverScopeContextOptional();
  const status = useDocumentTreeStore((s) => s.status);
  const error = useDocumentTreeStore((s) => s.error);
  const documentCount = useDocumentTreeStore((s) => s.documents.length);
  const viewportRef = React.useRef<HTMLDivElement>(null);

  React.useEffect(() => {
    void useDocumentTreeStore.getState().load({ force: true });
  }, []);

  const highlightedIndex = scope?.highlightedIndex ?? -1;
  React.useEffect(() => {
    const container = viewportRef.current;
    if (!container || highlightedIndex < 0) return;
    const highlighted =
      container.querySelector<HTMLElement>("[data-highlighted]");
    highlighted?.scrollIntoView({ block: "nearest" });
  }, [highlightedIndex]);

  const items = scope?.items ?? [];
  const query = scope?.query ?? "";

  if (items.length === 0) {
    if (status === "loading" && documentCount === 0) {
      return <MentionLoadingState />;
    }
    if (status === "error") {
      return (
        <MentionMessageState
          icon={<Warning className="size-5 text-[var(--ps-warning)]" />}
          title="Can't reach Parashell"
          detail={error ?? "Open a document in Parashell and try again."}
        />
      );
    }
    if (query.length > 0) {
      return (
        <MentionMessageState
          title="No matches"
          detail={`Nothing in the tree matches \u201c${query}\u201d.`}
        />
      );
    }
    return (
      <MentionMessageState
        title="No documents open"
        detail="Open a document in Parashell to reference its contents."
      />
    );
  }

  return (
    <div ref={viewportRef}>
      <ScrollArea className="max-h-72">
        <div className="flex flex-col gap-0.5 p-1">
          {items.map((item, index) => (
            <MentionRow key={item.id} item={item} index={index} />
          ))}
        </div>
      </ScrollArea>
    </div>
  );
}

function MentionPanelContent() {
  const scope = unstable_useTriggerPopoverScopeContextOptional();
  if (!scope?.open) return null;
  return (
    <>
      <div className="flex items-center justify-between border-b border-border/60 px-3 py-2">
        <span className="text-xs font-medium text-muted-foreground">
          Reference from Parashell
        </span>
        <span className="font-mono text-[10px] text-muted-foreground/70">
          name::object
        </span>
      </div>
      <MentionPanelBody />
    </>
  );
}

export function DocumentMentionPopover() {
  const documents = useDocumentTreeStore((s) => s.documents);
  const items = React.useMemo(
    () => buildDocumentMentionItems(documents),
    [documents],
  );
  const { adapter } = unstable_useMentionAdapter({
    items,
    includeModelContextTools: false,
    formatter: documentReferenceFormatter,
  });

  return (
    <ComposerPrimitive.Unstable_TriggerPopover
      char="@"
      adapter={adapter}
      className={cn(
        "absolute inset-x-0 bottom-full z-0 origin-bottom translate-y-6 overflow-hidden rounded-md border bg-popover pb-7 text-popover-foreground shadow-md",
        "animate-in fade-in-0 zoom-in-95 slide-in-from-bottom-4 duration-200",
      )}
    >
      <ComposerPrimitive.Unstable_TriggerPopover.Directive
        formatter={documentReferenceFormatter}
      />
      <MentionPanelContent />
    </ComposerPrimitive.Unstable_TriggerPopover>
  );
}
