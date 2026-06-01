"use client"

import * as React from "react"
import { CheckIcon } from "@phosphor-icons/react"
import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from "@/components/ui/tooltip"

const LEGAL_LINKS = {
  terms: "https://www.parashell.cloud/legal/terms",
  privacy: "https://www.parashell.cloud/legal/privacy",
  eula: "https://www.parashell.cloud/legal/eula",
} as const

async function copyToClipboard(text: string) {
  if (navigator.clipboard && window.isSecureContext) {
    await navigator.clipboard.writeText(text)
    return
  }

  const textarea = document.createElement("textarea")
  textarea.value = text
  textarea.setAttribute("readonly", "")
  textarea.style.position = "fixed"
  textarea.style.top = "-9999px"
  textarea.style.opacity = "0"
  document.body.appendChild(textarea)
  textarea.focus()
  textarea.select()

  try {
    const succeeded = document.execCommand("copy")
    if (!succeeded) {
      throw new Error("Copy command was rejected by the browser")
    }
  } finally {
    document.body.removeChild(textarea)
  }
}

function LegalLink({
  href,
  children,
}: {
  href: string
  children: React.ReactNode
}) {
  const [copied, setCopied] = React.useState(false)
  const timeoutRef = React.useRef<ReturnType<typeof setTimeout> | null>(null)

  React.useEffect(() => {
    return () => {
      if (timeoutRef.current) {
        clearTimeout(timeoutRef.current)
      }
    }
  }, [])

  const handleCopy = async () => {
    try {
      await copyToClipboard(href)
      setCopied(true)
      if (timeoutRef.current) {
        clearTimeout(timeoutRef.current)
      }
      timeoutRef.current = setTimeout(() => setCopied(false), 1500)
    } catch {
      setCopied(false)
    }
  }

  return (
    <Tooltip open={copied}>
      <TooltipTrigger asChild>
        <button
          type="button"
          onClick={handleCopy}
          className="rounded-sm underline underline-offset-2 transition-colors hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring/40 focus-visible:outline-none"
          aria-label={`Copy ${href} to clipboard`}
        >
          {children}
        </button>
      </TooltipTrigger>
      <TooltipContent side="top" className="flex items-center gap-1">
        <CheckIcon className="size-3" weight="bold" />
        copied
      </TooltipContent>
    </Tooltip>
  )
}

export function LegalNotice() {
  return (
    <p className="px-4 text-center text-xs leading-relaxed text-muted-foreground">
      By using Parashell, you agree to our{" "}
      <LegalLink href={LEGAL_LINKS.terms}>ToS</LegalLink>,{" "}
      <LegalLink href={LEGAL_LINKS.privacy}>Privacy Policy</LegalLink> and{" "}
      <LegalLink href={LEGAL_LINKS.eula}>EULA</LegalLink>.
    </p>
  )
}
