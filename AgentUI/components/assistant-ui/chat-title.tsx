"use client"

import * as React from "react"

import { useChatTitleStore } from "@/lib/chat-title-store"
import { resolvePhosphorIcon } from "@/lib/phosphor-icon"
import { cn } from "@/lib/utils"

export function ChatTitle({ className }: { className?: string }) {
  const name = useChatTitleStore((s) => s.name)
  const icon = useChatTitleStore((s) => s.icon)
  const setName = useChatTitleStore((s) => s.setName)

  const [draft, setDraft] = React.useState(name ?? "")
  const inputRef = React.useRef<HTMLInputElement>(null)

  React.useEffect(() => {
    setDraft(name ?? "")
  }, [name])

  const Icon = React.useMemo(
    () => (icon ? resolvePhosphorIcon(icon) : null),
    [icon]
  )

  if (!name || !Icon) return null

  const commit = () => {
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

  return (
    <div
      className={cn("flex items-center gap-2", className)}
      data-slot="chat-title"
    >
      <span className="flex size-6 shrink-0 items-center justify-center text-foreground">
        <Icon className="size-4.5" weight="duotone" aria-hidden />
      </span>
      <input
        ref={inputRef}
        value={draft}
        onChange={(event) => setDraft(event.target.value)}
        onBlur={commit}
        onKeyDown={handleKeyDown}
        aria-label="Chat title"
        spellCheck={false}
        className={cn(
          "min-w-0 max-w-[min(60vw,28rem)] rounded-md border border-transparent bg-transparent px-1.5 py-0.5 text-sm font-medium text-foreground outline-none transition-colors",
          "hover:border-input focus-visible:border-ring focus-visible:ring-[3px] focus-visible:ring-ring/50",
          "selection:bg-primary selection:text-primary-foreground"
        )}
        size={Math.max(draft.length, 1)}
      />
    </div>
  )
}
