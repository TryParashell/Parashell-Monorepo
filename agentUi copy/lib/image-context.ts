import type {
  ModelMessage,
  ToolModelMessage,
  ToolResultPart,
  UserModelMessage,
} from "ai"

export const DEFAULT_KEPT_IMAGES = 2

type ToolResultOutput = ToolResultPart["output"]
type ContentToolOutput = Extract<ToolResultOutput, { type: "content" }>
type ToolResultContentItem = ContentToolOutput["value"][number]

type ImageContentItem = Extract<
  ToolResultContentItem,
  { type: "media" } | { type: "file-data" } | { type: "image-data" }
>

type KeptImage = {
  data: string
  mediaType: string
  detail: "low" | "high" | undefined
}

function isContentOutput(
  output: ToolResultOutput
): output is ContentToolOutput {
  return (
    typeof output === "object" &&
    output !== null &&
    (output as { type?: unknown }).type === "content" &&
    Array.isArray((output as { value?: unknown }).value)
  )
}

function isImageItem(
  item: ToolResultContentItem
): item is ImageContentItem {
  if (item.type === "image-data") return true
  if (item.type === "media" || item.type === "file-data") {
    return (
      typeof item.mediaType === "string" &&
      item.mediaType.startsWith("image/")
    )
  }
  return false
}

function placeholderText(mediaType: string): string {
  return `[image omitted to conserve context — ${mediaType}. Call get_world_state for the current structured scene description, or re-capture the view if you need to see it again.]`
}

function countImagesInToolMessage(message: ToolModelMessage): number {
  let count = 0
  for (const part of message.content) {
    if (part.type !== "tool-result") continue
    if (!isContentOutput(part.output)) continue
    for (const item of part.output.value) {
      if (isImageItem(item)) count += 1
    }
  }
  return count
}

function rewriteToolMessage(
  message: ToolModelMessage,
  startGlobalIndex: number,
  resolve: (globalIndex: number) => KeptImage | null
): { message: ToolModelMessage; keptImages: KeptImage[] } {
  const keptImages: KeptImage[] = []
  let globalIndex = startGlobalIndex

  const newContent = message.content.map((part) => {
    if (part.type !== "tool-result") return part
    if (!isContentOutput(part.output)) return part

    const rebuilt: ToolResultContentItem[] = []
    for (const item of part.output.value) {
      if (!isImageItem(item)) {
        rebuilt.push(item)
        continue
      }
      const kept = resolve(globalIndex)
      globalIndex += 1
      rebuilt.push({ type: "text", text: placeholderText(item.mediaType) })
      if (kept) keptImages.push(kept)
    }

    const newPart: ToolResultPart = {
      ...part,
      output: { ...part.output, value: rebuilt },
    }
    return newPart
  })

  return {
    message: { ...message, content: newContent },
    keptImages,
  }
}

function buildImageUserMessage(images: KeptImage[]): UserModelMessage {
  return {
    role: "user",
    content: images.map((img) => ({
      type: "file" as const,
      data: img.data,
      mediaType: img.mediaType,
      ...(img.detail
        ? { providerOptions: { openai: { imageDetail: img.detail } } }
        : {}),
    })),
  }
}

export type ImageContextOptions = {
  keepLastImages?: number
  openAiDetail?: boolean
}

export function applyImageContextWindow(
  messages: ModelMessage[],
  options: ImageContextOptions = {}
): ModelMessage[] {
  const keepLastImages = Math.max(
    0,
    options.keepLastImages ?? DEFAULT_KEPT_IMAGES
  )
  const openAiDetail = options.openAiDetail === true

  const allImages: { data: string; mediaType: string }[] = []
  for (const message of messages) {
    if (message.role !== "tool") continue
    const toolMessage = message as ToolModelMessage
    for (const part of toolMessage.content) {
      if (part.type !== "tool-result") continue
      if (!isContentOutput(part.output)) continue
      for (const item of part.output.value) {
        if (isImageItem(item)) {
          allImages.push({ data: item.data, mediaType: item.mediaType })
        }
      }
    }
  }

  const totalImages = allImages.length
  if (totalImages === 0) return messages

  const keepFromIndex = totalImages - keepLastImages
  const lastImageIndex = totalImages - 1

  const resolve = (globalIndex: number): KeptImage | null => {
    if (keepLastImages === 0 || globalIndex < keepFromIndex) return null
    const source = allImages[globalIndex]
    let detail: KeptImage["detail"] = undefined
    if (openAiDetail) {
      detail = globalIndex === lastImageIndex ? undefined : "low"
    }
    return { data: source.data, mediaType: source.mediaType, detail }
  }

  let seenImages = 0
  const result: ModelMessage[] = []

  for (const message of messages) {
    if (message.role !== "tool") {
      result.push(message)
      continue
    }

    const toolMessage = message as ToolModelMessage
    const imagesHere = countImagesInToolMessage(toolMessage)
    if (imagesHere === 0) {
      result.push(message)
      continue
    }

    const { message: rewritten, keptImages } = rewriteToolMessage(
      toolMessage,
      seenImages,
      resolve
    )
    seenImages += imagesHere

    result.push(rewritten)
    if (keptImages.length > 0) {
      result.push(buildImageUserMessage(keptImages))
    }
  }

  return result
}

export function isOpenAiModel(model: string | undefined | null): boolean {
  if (!model) return false
  const normalized = model.toLowerCase()
  if (normalized.includes("openai/")) return true
  const tail = normalized.includes("/")
    ? normalized.slice(normalized.lastIndexOf("/") + 1)
    : normalized
  return (
    tail.startsWith("gpt-") ||
    tail.startsWith("gpt4") ||
    tail.startsWith("o1") ||
    tail.startsWith("o3") ||
    tail.startsWith("o4") ||
    tail.startsWith("chatgpt")
  )
}
