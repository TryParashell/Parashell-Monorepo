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
  const reasoningRef = React.useRef<boolean>(false)

  const computeReasoning = React.useCallback((modelId: string | null) => {
    if (!modelId) return false
    const model = useModelStore
      .getState()
      .models.find((m) => m.id === modelId)
    return model?.supportsReasoning === true
  }, [])

  React.useEffect(() => {
    reasoningRef.current = computeReasoning(
      useModelStore.getState().selectedModel
    )
    return useModelStore.subscribe((state) => {
      selectedModelRef.current = state.selectedModel
      reasoningRef.current = computeReasoning(state.selectedModel)
    })
  }, [computeReasoning])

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
              ...(reasoningRef.current ? { reasoning: true } : {}),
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
