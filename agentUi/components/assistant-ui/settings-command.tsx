"use client"

import * as React from "react"
import { Wrench } from "@phosphor-icons/react/dist/csr/Wrench"
import { CheckCircle } from "@phosphor-icons/react/dist/csr/CheckCircle"
import { XCircle } from "@phosphor-icons/react/dist/csr/XCircle"
import { CircleNotch } from "@phosphor-icons/react/dist/csr/CircleNotch"

import {
  CommandDialog,
  CommandGroup,
  CommandItem,
  CommandList,
} from "@/components/ui/command"
import { TooltipIconButton } from "@/components/assistant-ui/tooltip-icon-button"
import { useMcpStatusStore, isMcpConnected } from "@/lib/mcp/status-store"
import { cn } from "@/lib/utils"

function ConnectionStatus() {
  const status = useMcpStatusStore((s) => s.status)
  const connected = isMcpConnected(status)
  const pending = status === "waiting" || status === "connecting"

  if (pending) {
    return (
      <span className="ml-auto flex items-center gap-1.5 text-xs text-muted-foreground">
        <CircleNotch className="size-4 animate-spin" weight="bold" />
        Connecting
      </span>
    )
  }

  return (
    <span
      className={cn(
        "ml-auto flex items-center gap-1.5 text-xs font-medium",
        connected
          ? "text-[var(--ps-success)]"
          : "text-[var(--ps-error)]"
      )}
    >
      {connected ? (
        <CheckCircle className="size-4" weight="fill" />
      ) : (
        <XCircle className="size-4" weight="fill" />
      )}
      {connected ? "Connected" : "Not connected"}
    </span>
  )
}

export function SettingsCommand() {
  const [open, setOpen] = React.useState(false)

  return (
    <>
      <TooltipIconButton
        tooltip="Settings"
        side="bottom"
        variant="ghost"
        size="icon"
        className="aui-composer-settings size-8 rounded-full p-1 text-xs font-semibold hover:bg-muted-foreground/15 dark:border-muted-foreground/15 dark:hover:bg-muted-foreground/30"
        aria-label="Settings"
        onClick={() => setOpen(true)}
      >
        <Wrench className="aui-attachment-add-icon size-5" weight="light" />
      </TooltipIconButton>
      <CommandDialog
        open={open}
        onOpenChange={setOpen}
        title="Settings"
        description="Parashell integration status"
      >
        <CommandList>
          <CommandGroup heading="Integrations">
            <CommandItem
              value="parashell-cad"
              disabled
              className="data-[disabled=true]:opacity-100"
            >
              <Wrench className="size-5" weight="regular" />
              <span>Parashell CAD</span>
              <ConnectionStatus />
            </CommandItem>
          </CommandGroup>
        </CommandList>
      </CommandDialog>
    </>
  )
}
