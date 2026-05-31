"use client"

import * as React from "react"
import { AssistantRuntimeProvider } from "@assistant-ui/react"
import {
  AssistantChatTransport,
  useChatRuntime,
} from "@assistant-ui/react-ai-sdk"

import { FileUploadAttachmentAdapter } from "@/lib/attachment-adapter"
import { useModelStore } from "@/lib/model-store"

export function RuntimeProvider({ children }: { children: React.ReactNode }) {
  const selectedModelRef = React.useRef<string | null>(
    useModelStore.getState().selectedModel
  )

  React.useEffect(() => {
    return useModelStore.subscribe((state) => {
      selectedModelRef.current = state.selectedModel
    })
  }, [])

  const transport = React.useMemo(
    () =>
      new AssistantChatTransport({
        api: "/api/chat",
        prepareSendMessagesRequest: ({
          id,
          messages,
          trigger,
          messageId,
          requestMetadata,
          body,
        }) => {
          const model = selectedModelRef.current
          return {
            body: {
              ...body,
              id,
              messages,
              trigger,
              messageId,
              metadata: requestMetadata,
              ...(model ? { model } : {}),
            },
          }
        },
      }),
    []
  )

  const runtime = useChatRuntime({
    transport,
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
