"use client";

import * as React from "react";
import { useAssistantRuntime } from "@assistant-ui/react";
import type { Icon } from "@phosphor-icons/react";
import {
  ArchiveIcon,
  ChatIcon,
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
import { DiaTextReveal } from "@/components/magicui/dia-text-reveal";
import { cn } from "@/lib/utils";

const TEXT_CLASS = "text-sm font-medium";
const MAX_VISIBLE_CHARS = 17;
const PLACEHOLDER_NAME = "New chat";
const PLACEHOLDER_ICON = "Chat";
const REVEAL_DURATION = 1.4;
const REVEAL_DELAY = 0.12;
const REVEAL_COLORS = [
  "var(--ps-accent)",
  "var(--ps-accent-2)",
  "var(--ps-link)",
];
const FRESH_SESSION_MS = 4000;

function TitleIconMorph({ iconName }: { iconName: string }) {
  const [layers, setLayers] = React.useState<
    { key: number; name: string; out?: boolean }[]
  >(() => [{ key: 0, name: iconName }]);
  const keyRef = React.useRef(0);
  const prevRef = React.useRef(iconName);

  React.useEffect(() => {
    if (iconName === prevRef.current) return;
    prevRef.current = iconName;
    keyRef.current += 1;
    const nextKey = keyRef.current;
    setLayers((current) => [
      ...current.map((layer) => ({ ...layer, out: true })),
      { key: nextKey, name: iconName },
    ]);
    const timer = setTimeout(() => {
      setLayers([{ key: nextKey, name: iconName }]);
    }, 300);
    return () => clearTimeout(timer);
  }, [iconName]);

  return (
    <span className="relative size-4">
      {layers.map((layer) => {
        const Resolved: Icon = resolvePhosphorIcon(layer.name) ?? ChatIcon;
        return (
          <Resolved
            key={layer.key}
            weight="duotone"
            aria-hidden
            className={cn(
              "absolute inset-0 size-4 duration-300",
              layer.out
                ? "animate-out fade-out-0 zoom-out-50 fill-mode-forwards"
                : "animate-in fade-in-0 zoom-in-50",
            )}
          />
        );
      })}
    </span>
  );
}

export function ChatTitle({ className }: { className?: string }) {
  const runtime = useAssistantRuntime();

  const activeId = useChatSessionStore((s) => s.activeId);
  const session = useChatSessionStore((s) =>
    s.activeId ? (s.sessions[s.activeId] ?? null) : null,
  );
  const renameSession = useChatSessionStore((s) => s.renameSession);
  const toggleStarred = useChatSessionStore((s) => s.toggleStarred);

  const hasSession = activeId !== null && session !== null;
  const targetName = hasSession ? session!.name : PLACEHOLDER_NAME;
  const iconName = hasSession ? session!.icon : PLACEHOLDER_ICON;
  const starred = session?.starred ?? false;

  const [displayText, setDisplayText] = React.useState(targetName);
  const [phase, setPhase] = React.useState<"idle" | "animating">("idle");
  const [draft, setDraft] = React.useState(targetName);
  const [focused, setFocused] = React.useState(false);
  const [menuOpen, setMenuOpen] = React.useState(false);

  const inputRef = React.useRef<HTMLInputElement>(null);
  const displayRef = React.useRef(targetName);
  const timerRef = React.useRef<ReturnType<typeof setTimeout> | null>(null);
  const prevHasSessionRef = React.useRef(hasSession);

  const setDisplay = React.useCallback((text: string) => {
    displayRef.current = text;
    setDisplayText(text);
  }, []);

  const clearTimer = React.useCallback(() => {
    if (timerRef.current) {
      clearTimeout(timerRef.current);
      timerRef.current = null;
    }
  }, []);

  const runReveal = React.useCallback(
    (target: string) => {
      clearTimer();
      setDisplay(target);
      setDraft(target);
      setPhase("animating");
      timerRef.current = setTimeout(
        () => {
          setPhase("idle");
          setDraft(target);
        },
        Math.round((REVEAL_DELAY + REVEAL_DURATION) * 1000) + 150,
      );
    },
    [clearTimer, setDisplay],
  );

  React.useEffect(() => clearTimer, [clearTimer]);

  React.useEffect(() => {
    if (focused) return;

    const wasSession = prevHasSessionRef.current;
    prevHasSessionRef.current = hasSession;

    const justCreated =
      hasSession &&
      session !== null &&
      Date.now() - session.createdAt < FRESH_SESSION_MS;

    if (!wasSession && hasSession && justCreated) {
      runReveal(targetName);
      return;
    }

    clearTimer();
    setPhase("idle");
    setDisplay(targetName);
    setDraft(targetName);
  }, [
    activeId,
    hasSession,
    targetName,
    focused,
    session,
    runReveal,
    clearTimer,
    setDisplay,
  ]);

  const commit = () => {
    setFocused(false);
    if (!hasSession || activeId === null) return;
    const next = draft.trim();
    if (next.length === 0) {
      setDraft(targetName);
      return;
    }
    if (next !== targetName) {
      renameSession(activeId, next);
    } else {
      setDraft(targetName);
    }
  };

  const handleKeyDown = (event: React.KeyboardEvent<HTMLInputElement>) => {
    if (event.key === "Enter") {
      event.preventDefault();
      inputRef.current?.blur();
    } else if (event.key === "Escape") {
      event.preventDefault();
      setDraft(targetName);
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
      className={cn("flex min-w-0 items-center gap-1", className)}
      data-slot="chat-title"
    >
      <DropdownMenu
        open={hasSession ? menuOpen : false}
        onOpenChange={(open) => hasSession && setMenuOpen(open)}
      >
        <DropdownMenuTrigger asChild>
          <button
            type="button"
            disabled={!hasSession}
            aria-label={hasSession ? "Chat options" : "New chat"}
            className={cn(
              "group/title-icon relative flex size-6 shrink-0 items-center justify-center rounded-lg outline-none transition-colors duration-200",
              hasSession
                ? "cursor-pointer text-foreground hover:bg-white hover:text-black focus-visible:ring-[3px] focus-visible:ring-ring/50 data-[state=open]:bg-white data-[state=open]:text-black"
                : "cursor-default text-muted-foreground",
            )}
          >
            <span
              className={cn(
                "absolute inset-0 flex items-center justify-center transition-all duration-200",
                hasSession &&
                  "group-hover/title-icon:scale-75 group-hover/title-icon:opacity-0 group-data-[state=open]/title-icon:scale-75 group-data-[state=open]/title-icon:opacity-0",
              )}
            >
              <TitleIconMorph iconName={iconName} />
            </span>
            {hasSession ? (
              <InfoIcon
                weight="fill"
                aria-hidden
                className="absolute size-4 scale-75 opacity-0 transition-all duration-200 group-hover/title-icon:scale-100 group-hover/title-icon:opacity-100 group-data-[state=open]/title-icon:scale-100 group-data-[state=open]/title-icon:opacity-100"
              />
            ) : null}
          </button>
        </DropdownMenuTrigger>
        {hasSession ? (
          <DropdownMenuContent className="w-44" align="start">
            <DropdownMenuGroup>
              <DropdownMenuItem onSelect={() => toggleStarred(activeId!)}>
                <StarIcon weight={starred ? "fill" : "regular"} />
                {starred ? "Unstar" : "Star"}
              </DropdownMenuItem>
            </DropdownMenuGroup>
            <DropdownMenuSeparator />
            <DropdownMenuGroup>
              <DropdownMenuItem
                variant="destructive"
                onSelect={() => deleteChatSession(runtime, activeId!)}
              >
                <TrashIcon />
                Delete Chat
                <DropdownMenuShortcut>⌫</DropdownMenuShortcut>
              </DropdownMenuItem>
              <DropdownMenuItem
                onSelect={() => {
                  void archiveChatSession(runtime, activeId!);
                }}
              >
                <ArchiveIcon />
                Archive Chat
                <DropdownMenuShortcut>A</DropdownMenuShortcut>
              </DropdownMenuItem>
            </DropdownMenuGroup>
          </DropdownMenuContent>
        ) : null}
      </DropdownMenu>

      {hasSession ? (
        <span className="relative inline-flex min-w-0 shrink-0">
          <input
            ref={inputRef}
            value={draft}
            onChange={(event) => setDraft(event.target.value)}
            onFocus={() => {
              setFocused(true);
              clearTimer();
              setPhase("idle");
            }}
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
              phase === "animating" && "text-transparent caret-transparent",
            )}
            style={{
              width: `${Math.min(draft.length, MAX_VISIBLE_CHARS) + 2}ch`,
            }}
          />
          {phase === "animating" ? (
            <span
              aria-hidden
              className={cn(
                TEXT_CLASS,
                "pointer-events-none absolute inset-0 flex items-center border border-transparent px-1.5 py-0.5 whitespace-nowrap",
              )}
            >
              <DiaTextReveal
                key={`${activeId ?? "none"}-${displayText}`}
                text={displayText}
                colors={REVEAL_COLORS}
                duration={REVEAL_DURATION}
                delay={REVEAL_DELAY}
                className={TEXT_CLASS}
              />
            </span>
          ) : null}
        </span>
      ) : (
        <span
          aria-label={displayText}
          className={cn(
            TEXT_CLASS,
            "flex shrink-0 items-center px-1.5 py-0.5 whitespace-nowrap text-muted-foreground",
          )}
        >
          {displayText}
        </span>
      )}
    </div>
  );
}
