"use client"

import * as React from "react"
import { AssistantRuntimeProvider } from "@assistant-ui/react"
import { useChatRuntime } from "@assistant-ui/react-ai-sdk"

import { FileUploadAttachmentAdapter } from "@/lib/attachment-adapter"

export function RuntimeProvider({ children }: { children: React.ReactNode }) {
  const runtime = useChatRuntime({
    adapters: {
      attachments: new FileUploadAttachmentAdapter(),
    },
  })

  return (
    <AssistantRuntimeProvider runtime={runtime}>
      {children}
    </AssistantRuntimeProvider>
  )
}
