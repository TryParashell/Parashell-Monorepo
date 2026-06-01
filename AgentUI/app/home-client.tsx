"use client"

import { TooltipProvider } from "@/components/ui/tooltip"
import { RuntimeProvider } from "@/components/assistant-ui/runtime-provider"
import { Thread } from "@/components/assistant-ui/thread"
import { ClientGate } from "@/components/client-gate"

export function HomeClient() {
  return (
    <ClientGate>
      <RuntimeProvider>
        <TooltipProvider delayDuration={0}>
          <div className="h-svh overflow-hidden bg-background">
            <Thread />
          </div>
        </TooltipProvider>
      </RuntimeProvider>
    </ClientGate>
  )
}
