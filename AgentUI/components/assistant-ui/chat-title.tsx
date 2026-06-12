"use client";

import * as React from "react";
import { useAssistantRuntime } from "@assistant-ui/react";
import {
  ArchiveIcon,
  InfoIcon,
  StarIcon,
  TrashIcon,
} from "@phosphor-icons/react";

import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuShortcut,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { useChatSessionStore } from "@/lib/chat-session-store";
import { archiveChatSession, deleteChatSession } from "@/lib/chat-session-sync";
import { resolvePhosphorIcon } from "@/lib/phosphor-icon";
import { cn } from "@/lib/utils";

const TEXT_CLASS = "text-sm font-medium";
const MAX_VISIBLE_CHARS = 17;

export function ChatTitle({ className }: { className?: string }) {
  const runtime = useAssistantRuntime();

  const activeId = useChatSessionStore((s) => s.activeId);
  const session = useChatSessionStore((s) =>
    s.activeId ? (s.sessions[s.activeId] ?? null) : null,
  );
  const renameSession = useChatSessionStore((s) => s.renameSession);
  const toggleStarred = useChatSessionStore((s) => s.toggleStarred);

  const name = session?.name ?? null;
  const icon = session?.icon ?? null;
  const starred = session?.starred ?? false;

  const [draft, setDraft] = React.useState(name ?? "");
  const [focused, setFocused] = React.useState(false);
  const [menuOpen, setMenuOpen] = React.useState(false);

  const inputRef = React.useRef<HTMLInputElement>(null);

  React.useEffect(() => {
    setDraft(name ?? "");
  }, [name]);

  const Icon = React.useMemo(
    () => (icon ? resolvePhosphorIcon(icon) : null),
    [icon],
  );

  if (!activeId || !name || !Icon) return null;

  const commit = () => {
    setFocused(false);
    const next = draft.trim();
    if (next.length === 0) {
      setDraft(name);
      return;
    }
    if (next !== name) {
      renameSession(activeId, next);
    } else {
      setDraft(name);
    }
  };

  const handleKeyDown = (event: React.KeyboardEvent<HTMLInputElement>) => {
    if (event.key === "Enter") {
      event.preventDefault();
      inputRef.current?.blur();
    } else if (event.key === "Escape") {
      event.preventDefault();
      setDraft(name);
      inputRef.current?.blur();
    }
  };

  const handleWheel = (event: React.WheelEvent<HTMLInputElement>) => {
    const el = inputRef.current;
    if (!el || !focused) return;
    const overflow = el.scrollWidth - el.clientWidth;
    if (overflow <= 0) return;
    const delta =
      Math.abs(event.deltaX) > Math.abs(event.deltaY)
        ? event.deltaX
        : event.deltaY;
    if (delta === 0) return;
    const atStart = el.scrollLeft <= 0;
    const atEnd = el.scrollLeft >= overflow;
    if ((delta < 0 && !atStart) || (delta > 0 && !atEnd)) {
      event.preventDefault();
      el.scrollLeft += delta;
    }
  };

  return (
    <div
      className={cn("flex min-w-0 items-center gap-2", className)}
      data-slot="chat-title"
    >
      <DropdownMenu open={menuOpen} onOpenChange={setMenuOpen}>
        <DropdownMenuTrigger asChild>
          <button
            type="button"
            aria-label="Chat options"
            className={cn(
              "group/title-icon relative flex size-7 shrink-0 cursor-pointer items-center justify-center rounded-lg border border-border text-foreground outline-none transition-colors duration-200",
              "hover:border-white hover:bg-white hover:text-black",
              "focus-visible:border-ring focus-visible:ring-[3px] focus-visible:ring-ring/50",
              "data-[state=open]:border-white data-[state=open]:bg-white data-[state=open]:text-black",
            )}
          >
            <Icon
              weight="duotone"
              aria-hidden
              className={cn(
                "absolute size-4 transition-all duration-200",
                "opacity-100 group-hover/title-icon:opacity-0 group-hover/title-icon:scale-75",
                "group-data-[state=open]/title-icon:opacity-0 group-data-[state=open]/title-icon:scale-75",
              )}
            />
            <InfoIcon
              weight="fill"
              aria-hidden
              className={cn(
                "absolute size-4 transition-all duration-200",
                "scale-75 opacity-0 group-hover/title-icon:scale-100 group-hover/title-icon:opacity-100",
                "group-data-[state=open]/title-icon:scale-100 group-data-[state=open]/title-icon:opacity-100",
              )}
            />
          </button>
        </DropdownMenuTrigger>
        <DropdownMenuContent className="w-44" align="start">
          <DropdownMenuGroup>
            <DropdownMenuItem onSelect={() => toggleStarred(activeId)}>
              <StarIcon weight={starred ? "fill" : "regular"} />
              {starred ? "Unstar" : "Star"}
            </DropdownMenuItem>
          </DropdownMenuGroup>
          <DropdownMenuSeparator />
          <DropdownMenuGroup>
            <DropdownMenuItem
              variant="destructive"
              onSelect={() => deleteChatSession(runtime, activeId)}
            >
              <TrashIcon />
              Delete Chat
              <DropdownMenuShortcut>⌫</DropdownMenuShortcut>
            </DropdownMenuItem>
            <DropdownMenuItem
              onSelect={() => archiveChatSession(runtime, activeId)}
            >
              <ArchiveIcon />
              Archive Chat
              <DropdownMenuShortcut>A</DropdownMenuShortcut>
            </DropdownMenuItem>
          </DropdownMenuGroup>
        </DropdownMenuContent>
      </DropdownMenu>

      <input
        ref={inputRef}
        value={draft}
        onChange={(event) => setDraft(event.target.value)}
        onFocus={() => setFocused(true)}
        onBlur={commit}
        onKeyDown={handleKeyDown}
        onWheel={handleWheel}
        aria-label="Chat title"
        spellCheck={false}
        size={Math.min(Math.max(draft.length, 1), MAX_VISIBLE_CHARS)}
        className={cn(
          TEXT_CLASS,
          "shrink-0 rounded-md border border-transparent bg-transparent px-1.5 py-0.5 text-foreground outline-none transition-colors",
          "overflow-x-auto text-ellipsis whitespace-nowrap [scrollbar-width:none] [&::-webkit-scrollbar]:hidden",
          "hover:border-input focus-visible:border-ring focus-visible:ring-[3px] focus-visible:ring-ring/50",
          "selection:bg-primary selection:text-primary-foreground",
        )}
        style={{ width: `${Math.min(draft.length, MAX_VISIBLE_CHARS) + 2}ch` }}
      />
    </div>
  );
}
