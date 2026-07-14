"use client";

import * as React from "react";
import { UsersThreeIcon, XIcon } from "@phosphor-icons/react";

import { Button } from "@/components/ui/button";
import { ScrollArea } from "@/components/ui/scroll-area";
import { cn } from "@/lib/utils";
import { useChatSessionStore } from "@/lib/chat-session-store";
import { useSubagentStore, subagentIsActive } from "@/lib/subagents/store";
import { SubagentCard } from "@/components/subagents/subagent-card";
import { useSubagentPanelStore } from "@/lib/subagents/panel-store";

function useChatSubagentIds(): { ids: string[]; activeCount: number } {
  const activeChatId = useChatSessionStore((s) => s.activeId);
  const subagents = useSubagentStore((s) => s.subagents);
  const order = useSubagentStore((s) => s.order);

  return React.useMemo(() => {
    if (!activeChatId) return { ids: [], activeCount: 0 };
    const ids = order.filter((id) => {
      const view = subagents[id];
      return view !== undefined && view.chatId === activeChatId;
    });
    const activeCount = ids.filter((id) =>
      subagentIsActive(subagents[id]),
    ).length;
    return { ids, activeCount };
  }, [activeChatId, subagents, order]);
}

export function SubagentPanelToggle() {
  const { ids, activeCount } = useChatSubagentIds();
  const toggle = useSubagentPanelStore((s) => s.toggle);

  if (ids.length === 0) return null;

  return (
    <Button
      type="button"
      variant="ghost"
      size="sm"
      className="h-7 gap-1.5 px-2 text-xs"
      onClick={toggle}
      aria-label="Toggle subagents panel"
    >
      <UsersThreeIcon size={15} weight="duotone" />
      <span>Subagents</span>
      {activeCount > 0 ? (
        <span className="flex items-center gap-1 rounded-full bg-primary/15 px-1.5 text-[0.625rem] font-medium text-primary">
          <span className="size-1.5 animate-pulse rounded-full bg-primary" />
          {activeCount}
        </span>
      ) : (
        <span className="rounded-full bg-muted px-1.5 text-[0.625rem] font-medium text-muted-foreground">
          {ids.length}
        </span>
      )}
    </Button>
  );
}

export function SubagentPanel() {
  const { ids } = useChatSubagentIds();
  const open = useSubagentPanelStore((s) => s.open);
  const close = useSubagentPanelStore((s) => s.close);

  if (ids.length === 0) return null;

  return (
    <aside
      aria-hidden={!open}
      className={cn(
        "absolute inset-y-0 right-0 z-40 flex w-[min(24rem,90vw)] flex-col border-l border-border bg-background shadow-xl transition-transform duration-300 ease-out",
        open ? "translate-x-0" : "pointer-events-none translate-x-full",
      )}
    >
      <div className="flex h-9 shrink-0 items-center gap-2 border-b border-border px-3">
        <UsersThreeIcon size={15} weight="duotone" className="text-primary" />
        <span className="text-xs font-medium text-foreground">Subagents</span>
        <span className="text-[0.625rem] text-muted-foreground">
          {ids.length}
        </span>
        <Button
          type="button"
          variant="ghost"
          size="icon"
          className="ml-auto size-7"
          onClick={close}
          aria-label="Close subagents panel"
        >
          <XIcon size={15} />
        </Button>
      </div>
      <ScrollArea className="flex-1">
        <div className="flex flex-col gap-2 p-3">
          {ids.map((id) => (
            <SubagentCard key={id} subagentId={id} />
          ))}
        </div>
      </ScrollArea>
    </aside>
  );
}
