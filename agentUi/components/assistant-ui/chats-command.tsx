"use client";

import * as React from "react";
import { useAssistantRuntime } from "@assistant-ui/react";
import {
  ArchiveIcon,
  ArrowSquareOutIcon,
  PlusIcon,
  StarIcon,
  TrashIcon,
} from "@phosphor-icons/react";

import { Button } from "@/components/ui/button";
import {
  CommandDialog,
  CommandEmpty,
  CommandGroup,
  CommandInput,
  CommandItem,
  CommandList,
} from "@/components/ui/command";
import { ScrollArea } from "@/components/ui/scroll-area";
import {
  useChatSessionStore,
  type ChatSession,
} from "@/lib/chat-session-store";
import {
  archiveChatSession,
  deleteChatSession,
  openChatSession,
  startNewChat,
} from "@/lib/chat-session-sync";
import { resolvePhosphorIcon } from "@/lib/phosphor-icon";
import { cn } from "@/lib/utils";

const MAX_VISIBLE = 50;
const MAX_TITLE_CHARS = 17;

function truncate(value: string): string {
  if (value.length <= MAX_TITLE_CHARS) return value;
  return `${value.slice(0, MAX_TITLE_CHARS - 1).trimEnd()}…`;
}

function sortSessions(a: ChatSession, b: ChatSession): number {
  if (a.starred !== b.starred) return a.starred ? -1 : 1;
  return b.updatedAt - a.updatedAt;
}

function ChatRow({
  session,
  onClose,
}: {
  session: ChatSession;
  onClose: () => void;
}) {
  const runtime = useAssistantRuntime();
  const toggleStarred = useChatSessionStore((s) => s.toggleStarred);
  const activeId = useChatSessionStore((s) => s.activeId);

  const Icon = resolvePhosphorIcon(session.icon);
  const isActive = activeId === session.id;

  const open = () => {
    void openChatSession(runtime, session.id);
    onClose();
  };

  return (
    <CommandItem
      value={`${session.name} ${session.id}`}
      onSelect={open}
      className={cn("group/chat-row gap-0 px-1.5", isActive && "bg-accent/60")}
    >
      <span
        role="button"
        tabIndex={-1}
        aria-label={session.starred ? "Unstar chat" : "Star chat"}
        onClick={(event) => {
          event.stopPropagation();
          toggleStarred(session.id);
        }}
        onPointerDown={(event) => event.stopPropagation()}
        className="flex size-7 shrink-0 cursor-pointer items-center justify-center rounded-md hover:bg-muted"
      >
        <StarIcon
          weight={session.starred ? "fill" : "regular"}
          className={cn(
            "size-4",
            session.starred ? "text-amber-400! " : "text-muted-foreground",
          )}
        />
      </span>

      <span className="flex size-7 shrink-0 items-center justify-center">
        {Icon ? (
          <Icon weight="duotone" className="size-4 text-foreground!" />
        ) : null}
      </span>

      <span className="min-w-0 flex-1 truncate px-1.5 text-sm font-medium text-foreground">
        {truncate(session.name)}
      </span>

      <span className="flex shrink-0 items-center gap-0.5 opacity-60 transition-opacity group-data-[selected=true]/chat-row:opacity-100">
        <span
          role="button"
          tabIndex={-1}
          aria-label="Open chat"
          onClick={(event) => {
            event.stopPropagation();
            open();
          }}
          onPointerDown={(event) => event.stopPropagation()}
          className="flex size-7 cursor-pointer items-center justify-center rounded-md hover:bg-muted"
        >
          <ArrowSquareOutIcon className="size-4 text-foreground!" />
        </span>
        <span
          role="button"
          tabIndex={-1}
          aria-label="Archive chat"
          onClick={(event) => {
            event.stopPropagation();
            void archiveChatSession(runtime, session.id);
          }}
          onPointerDown={(event) => event.stopPropagation()}
          className="flex size-7 cursor-pointer items-center justify-center rounded-md hover:bg-muted"
        >
          <ArchiveIcon className="size-4 text-foreground!" />
        </span>
        <span
          role="button"
          tabIndex={-1}
          aria-label="Delete chat"
          onClick={(event) => {
            event.stopPropagation();
            void deleteChatSession(runtime, session.id);
          }}
          onPointerDown={(event) => event.stopPropagation()}
          className="flex size-7 cursor-pointer items-center justify-center rounded-md hover:bg-destructive/10"
        >
          <TrashIcon className="size-4 text-destructive!" />
        </span>
      </span>
    </CommandItem>
  );
}

export function ChatsCommand() {
  const [open, setOpen] = React.useState(false);
  const runtime = useAssistantRuntime();
  const sessions = useChatSessionStore((s) => s.sessions);

  const visible = React.useMemo(() => {
    return Object.values(sessions)
      .filter((session) => !session.archived)
      .sort(sortSessions)
      .slice(0, MAX_VISIBLE);
  }, [sessions]);

  const handleNewChat = () => {
    void startNewChat(runtime);
    setOpen(false);
  };

  return (
    <>
      <Button
        type="button"
        variant="ghost"
        size="sm"
        className="h-7 px-2.5 text-xs font-medium"
        onClick={() => setOpen(true)}
      >
        Chats
      </Button>
      <CommandDialog
        open={open}
        onOpenChange={setOpen}
        title="Chats"
        description="Search and open your chats"
        className="sm:max-w-xl"
      >
        <div className="relative">
          <CommandInput placeholder="Search chats..." />
          <Button
            type="button"
            variant="ghost"
            size="icon"
            aria-label="New chat"
            onClick={handleNewChat}
            className="absolute top-1/2 right-10 size-7 -translate-y-1/2"
          >
            <PlusIcon weight="bold" className="size-4 text-foreground!" />
          </Button>
        </div>
        <CommandList className="max-h-none overflow-y-visible">
          <CommandEmpty>No chats found.</CommandEmpty>
          <ScrollArea className="max-h-[min(60vh,18.5rem)]">
            <CommandGroup heading={`Chats (${visible.length})`}>
              {visible.map((session) => (
                <ChatRow
                  key={session.id}
                  session={session}
                  onClose={() => setOpen(false)}
                />
              ))}
            </CommandGroup>
          </ScrollArea>
        </CommandList>
      </CommandDialog>
    </>
  );
}
