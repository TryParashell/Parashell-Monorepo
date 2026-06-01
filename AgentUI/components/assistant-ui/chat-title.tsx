"use client"

import * as React from "react"

import { useChatTitleStore } from "@/lib/chat-title-store"
import { resolvePhosphorIcon } from "@/lib/phosphor-icon"
import { cn } from "@/lib/utils"

const TEXT_CLASS = "text-sm font-medium"

export function ChatTitle({ className }: { className?: string }) {
  const name = useChatTitleStore((s) => s.name)
  const icon = useChatTitleStore((s) => s.icon)
  const setName = useChatTitleStore((s) => s.setName)

  const [draft, setDraft] = React.useState(name ?? "")
  const [focused, setFocused] = React.useState(false)
  const [textWidth, setTextWidth] = React.useState(0)

  const inputRef = React.useRef<HTMLInputElement>(null)
  const mirrorRef = React.useRef<HTMLSpanElement>(null)

  React.useEffect(() => {
    setDraft(name ?? "")
  }, [name])

  React.useLayoutEffect(() => {
    if (mirrorRef.current) {
      setTextWidth(mirrorRef.current.getBoundingClientRect().width)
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

  return (
    <div
      className={cn("flex min-w-0 items-center gap-2", className)}
      data-slot="chat-title"
    >
      <span className="flex size-6 shrink-0 items-center justify-center text-foreground">
        <Icon className="size-4.5" weight="duotone" aria-hidden />
      </span>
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
          "max-w-[75cqw] rounded-md border border-transparent bg-transparent px-1.5 py-0.5 text-foreground outline-none transition-colors",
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
          "pointer-events-none invisible absolute -left-[9999px] top-0 px-1.5 whitespace-pre"
        )}
      >
        {draft || " "}
      </span>
    </div>
  )
}
