"use client"

import { TooltipProvider } from "@/components/ui/tooltip"
import { RuntimeProvider } from "@/components/assistant-ui/runtime-provider"
import { Thread } from "@/components/assistant-ui/thread"

export default function Home() {
  return (
    <RuntimeProvider>
      <TooltipProvider delayDuration={0}>
        <div className="h-svh overflow-hidden bg-background">
          <Thread />
        </div>
      </TooltipProvider>
    </RuntimeProvider>
  )
}
