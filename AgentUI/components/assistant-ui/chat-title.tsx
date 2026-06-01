"use client"

import * as React from "react"
import { useAssistantRuntime } from "@assistant-ui/react"
import { ArchiveIcon, InfoIcon, StarIcon, TrashIcon } from "@phosphor-icons/react"

import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuShortcut,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { useChatTitleStore } from "@/lib/chat-title-store"
import { resolvePhosphorIcon } from "@/lib/phosphor-icon"
import { cn } from "@/lib/utils"

const TEXT_CLASS = "text-sm font-medium"

export function ChatTitle({ className }: { className?: string }) {
  const runtime = useAssistantRuntime()

  const name = useChatTitleStore((s) => s.name)
  const icon = useChatTitleStore((s) => s.icon)
  const starred = useChatTitleStore((s) => s.starred)
  const setName = useChatTitleStore((s) => s.setName)
  const toggleStarred = useChatTitleStore((s) => s.toggleStarred)
  const reset = useChatTitleStore((s) => s.reset)

  const [draft, setDraft] = React.useState(name ?? "")
  const [focused, setFocused] = React.useState(false)
  const [menuOpen, setMenuOpen] = React.useState(false)
  const [textWidth, setTextWidth] = React.useState(0)

  const inputRef = React.useRef<HTMLInputElement>(null)
  const mirrorRef = React.useRef<HTMLSpanElement>(null)

  React.useEffect(() => {
    setDraft(name ?? "")
  }, [name])

  React.useEffect(() => {
    const el = mirrorRef.current
    if (!el) return
    const measure = () => setTextWidth(el.getBoundingClientRect().width)
    measure()
    const observer = new ResizeObserver(measure)
    observer.observe(el)
    let cancelled = false
    if (typeof document !== "undefined" && document.fonts?.ready) {
      document.fonts.ready.then(() => {
        if (!cancelled) measure()
      })
    }
    return () => {
      cancelled = true
      observer.disconnect()
    }
  }, [draft])

  const Icon = React.useMemo(
    () => (icon ? resolvePhosphorIcon(icon) : null),
    [icon]
  )

  if (!name || !Icon) return null

  const commit = () => {
    setFocused(false)
    const next = draft.trim()
    if (next.length === 0) {
      setDraft(name)
      return
    }
    if (next !== name) {
      setName(next)
    } else {
      setDraft(name)
    }
  }

  const handleKeyDown = (event: React.KeyboardEvent<HTMLInputElement>) => {
    if (event.key === "Enter") {
      event.preventDefault()
      inputRef.current?.blur()
    } else if (event.key === "Escape") {
      event.preventDefault()
      setDraft(name)
      inputRef.current?.blur()
    }
  }

  const handleWheel = (event: React.WheelEvent<HTMLInputElement>) => {
    const el = inputRef.current
    if (!el || !focused) return
    const overflow = el.scrollWidth - el.clientWidth
    if (overflow <= 0) return
    const delta =
      Math.abs(event.deltaX) > Math.abs(event.deltaY)
        ? event.deltaX
        : event.deltaY
    if (delta === 0) return
    const atStart = el.scrollLeft <= 0
    const atEnd = el.scrollLeft >= overflow
    if ((delta < 0 && !atStart) || (delta > 0 && !atEnd)) {
      event.preventDefault()
      el.scrollLeft += delta
    }
  }

  const clearChat = () => {
    runtime.thread.reset()
    reset()
  }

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
              "group/title-icon relative flex size-7 shrink-0 items-center justify-center rounded-md border border-border text-foreground outline-none transition-colors duration-200",
              "hover:border-white hover:bg-white hover:text-black",
              "focus-visible:border-ring focus-visible:ring-[3px] focus-visible:ring-ring/50",
              "data-[state=open]:border-white data-[state=open]:bg-white data-[state=open]:text-black"
            )}
          >
            <Icon
              weight="duotone"
              aria-hidden
              className={cn(
                "absolute size-4 transition-all duration-200",
                "opacity-100 group-hover/title-icon:opacity-0 group-hover/title-icon:scale-75",
                "group-data-[state=open]/title-icon:opacity-0 group-data-[state=open]/title-icon:scale-75"
              )}
            />
            <InfoIcon
              weight="fill"
              aria-hidden
              className={cn(
                "absolute size-4 transition-all duration-200",
                "scale-75 opacity-0 group-hover/title-icon:scale-100 group-hover/title-icon:opacity-100",
                "group-data-[state=open]/title-icon:scale-100 group-data-[state=open]/title-icon:opacity-100"
              )}
            />
          </button>
        </DropdownMenuTrigger>
        <DropdownMenuContent className="w-44" align="start">
          <DropdownMenuGroup>
            <DropdownMenuItem onSelect={() => toggleStarred()}>
              <StarIcon weight={starred ? "fill" : "regular"} />
              {starred ? "Unstar" : "Star"}
            </DropdownMenuItem>
          </DropdownMenuGroup>
          <DropdownMenuSeparator />
          <DropdownMenuGroup>
            <DropdownMenuItem variant="destructive" onSelect={clearChat}>
              <TrashIcon />
              Delete Chat
              <DropdownMenuShortcut>⌫</DropdownMenuShortcut>
            </DropdownMenuItem>
            <DropdownMenuItem onSelect={clearChat}>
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
        style={{ width: textWidth ? `${Math.ceil(textWidth)}px` : undefined }}
        className={cn(
          TEXT_CLASS,
          "max-w-[75cqw] shrink-0 rounded-md border border-transparent bg-transparent px-1.5 py-0.5 text-foreground outline-none transition-colors",
          "overflow-x-auto text-ellipsis whitespace-nowrap [scrollbar-width:none] [&::-webkit-scrollbar]:hidden",
          "hover:border-input focus-visible:border-ring focus-visible:ring-[3px] focus-visible:ring-ring/50",
          "selection:bg-primary selection:text-primary-foreground"
        )}
      />
      <span
        ref={mirrorRef}
        aria-hidden
        className={cn(
          TEXT_CLASS,
          "pointer-events-none invisible fixed -left-[9999px] top-0 box-content border border-transparent px-1.5 whitespace-pre"
        )}
      >
        {draft || " "}
      </span>
    </div>
  )
}
