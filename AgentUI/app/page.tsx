"use client"

import { PaperPlaneTilt } from "@phosphor-icons/react/dist/csr/PaperPlaneTilt"

import {
  SidebarInset,
  SidebarProvider,
  SidebarTrigger,
} from "@/components/ui/sidebar"
import { Separator } from "@/components/ui/separator"
import { RuntimeProvider } from "@/components/assistant-ui/runtime-provider"
import { AppSidebar } from "@/components/assistant-ui/app-sidebar"
import { Thread } from "@/components/assistant-ui/thread"

export default function Home() {
  return (
    <RuntimeProvider>
      <SidebarProvider>
        <AppSidebar />
        <SidebarInset className="h-svh overflow-hidden">
          <header className="flex h-12 shrink-0 items-center gap-2 border-b border-border px-3">
            <SidebarTrigger className="-ml-1" />
            <Separator
              orientation="vertical"
              className="mr-1 data-[orientation=vertical]:h-4"
            />
            <div className="flex items-center gap-2">
              <PaperPlaneTilt
                className="size-4 text-primary"
                weight="duotone"
              />
              <span className="text-sm font-medium">Chat</span>
            </div>
            <span className="ml-auto text-xs text-muted-foreground">
              Attachments up to 5 MB
            </span>
          </header>
          <div className="min-h-0 flex-1">
            <Thread />
          </div>
        </SidebarInset>
      </SidebarProvider>
    </RuntimeProvider>
  )
}
