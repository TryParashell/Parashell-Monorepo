import type {
  AttachmentAdapter,
  CompleteAttachment,
  PendingAttachment,
} from "@assistant-ui/react"

export const MAX_ATTACHMENT_BYTES = 5 * 1024 * 1024

const IMAGE_TYPES = ["image/jpeg", "image/png", "image/gif", "image/webp"]

function readAsDataURL(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => {
      if (typeof reader.result === "string") {
        resolve(reader.result)
      } else {
        reject(new Error("Failed to read file as data URL"))
      }
    }
    reader.onerror = () =>
      reject(reader.error ?? new Error("Failed to read file"))
    reader.readAsDataURL(file)
  })
}

function attachmentType(file: File): PendingAttachment["type"] {
  if (IMAGE_TYPES.includes(file.type)) return "image"
  if (file.type === "application/pdf" || file.type.startsWith("text/")) {
    return "document"
  }
  return "file"
}

export class FileUploadAttachmentAdapter implements AttachmentAdapter {
  public accept =
    "image/jpeg,image/png,image/gif,image/webp,application/pdf,text/plain,text/markdown,application/json,text/csv"

  public async add({ file }: { file: File }): Promise<PendingAttachment> {
    if (file.size > MAX_ATTACHMENT_BYTES) {
      throw new Error(
        `"${file.name}" is ${(file.size / (1024 * 1024)).toFixed(1)} MB. The maximum attachment size is 5 MB.`
      )
    }

    return {
      id: crypto.randomUUID(),
      type: attachmentType(file),
      name: file.name,
      contentType: file.type || "application/octet-stream",
      file,
      status: { type: "requires-action", reason: "composer-send" },
    }
  }

  public async send(
    attachment: PendingAttachment
  ): Promise<CompleteAttachment> {
    const dataUrl = await readAsDataURL(attachment.file)
    const type = attachmentType(attachment.file)

    if (type === "image") {
      return {
        ...attachment,
        status: { type: "complete" },
        content: [
          {
            type: "image",
            image: dataUrl,
          },
        ],
      }
    }

    return {
      ...attachment,
      status: { type: "complete" },
      content: [
        {
          type: "file",
          mimeType: attachment.contentType ?? "application/octet-stream",
          filename: attachment.name,
          data: dataUrl,
        },
      ],
    }
  }

  public async remove(): Promise<void> {
    return undefined
  }
}
