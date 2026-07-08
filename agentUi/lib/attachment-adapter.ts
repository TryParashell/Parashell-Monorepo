import type {
  AttachmentAdapter,
  CompleteAttachment,
  PendingAttachment,
} from "@assistant-ui/react";

import { useAuthStore } from "@/lib/auth/auth-store";

const MAX_ATTACHMENT_BYTES = 5 * 1024 * 1024;

const IMAGE_TYPES = ["image/jpeg", "image/png", "image/gif", "image/webp"];

const offloadedImageUrls = new Map<string, string>();

function readAsDataURL(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => {
      if (typeof reader.result === "string") {
        resolve(reader.result);
      } else {
        reject(new Error("Failed to read file as data URL"));
      }
    };
    reader.onerror = () =>
      reject(reader.error ?? new Error("Failed to read file"));
    reader.readAsDataURL(file);
  });
}

function attachmentType(file: File): PendingAttachment["type"] {
  if (IMAGE_TYPES.includes(file.type)) return "image";
  if (file.type === "application/pdf" || file.type.startsWith("text/")) {
    return "document";
  }
  return "file";
}

async function offloadDataUrl(dataUrl: string): Promise<string> {
  let response: Response;
  try {
    const token = useAuthStore.getState().getAccessToken();
    const headers: Record<string, string> = {
      "content-type": "application/json",
    };
    if (token) {
      headers.Authorization = `Bearer ${token}`;
    }
    response = await fetch("/api/offload", {
      method: "POST",
      headers,
      body: JSON.stringify({ data_url: dataUrl }),
    });
  } catch (err) {
    throw new Error(
      `Image upload failed: ${err instanceof Error ? err.message : String(err)}`,
    );
  }

  if (!response.ok) {
    let detail = `status ${response.status}`;
    try {
      const parsed = (await response.json()) as { error?: unknown };
      if (typeof parsed.error === "string" && parsed.error.length > 0) {
        detail = parsed.error;
      }
    } catch {
      detail = `status ${response.status}`;
    }
    throw new Error(`Image upload failed: ${detail}`);
  }

  const parsed = (await response.json()) as { url?: unknown };
  if (typeof parsed.url !== "string" || parsed.url.length === 0) {
    throw new Error("Image upload failed: no url returned.");
  }
  return parsed.url;
}

export class FileUploadAttachmentAdapter implements AttachmentAdapter {
  public accept =
    "image/jpeg,image/png,image/gif,image/webp,application/pdf,text/plain,text/markdown,application/json,text/csv";

  public async *add({
    file,
  }: {
    file: File;
  }): AsyncGenerator<PendingAttachment, void> {
    if (file.size > MAX_ATTACHMENT_BYTES) {
      throw new Error(
        `"${file.name}" is ${(file.size / (1024 * 1024)).toFixed(1)} MB. The maximum attachment size is 5 MB.`,
      );
    }

    const id = crypto.randomUUID();
    const type = attachmentType(file);
    const base = {
      id,
      type,
      name: file.name,
      contentType: file.type || "application/octet-stream",
      file,
    };

    if (type !== "image") {
      yield {
        ...base,
        status: { type: "requires-action", reason: "composer-send" },
      };
      return;
    }

    yield {
      ...base,
      status: { type: "running", reason: "uploading", progress: 0 },
    };

    const dataUrl = await readAsDataURL(file);
    const url = await offloadDataUrl(dataUrl);
    offloadedImageUrls.set(id, url);

    yield {
      ...base,
      status: { type: "requires-action", reason: "composer-send" },
    };
  }

  public async send(
    attachment: PendingAttachment,
  ): Promise<CompleteAttachment> {
    const type = attachmentType(attachment.file);

    if (type === "image") {
      let url = offloadedImageUrls.get(attachment.id);
      if (!url) {
        const dataUrl = await readAsDataURL(attachment.file);
        url = await offloadDataUrl(dataUrl);
      }
      offloadedImageUrls.delete(attachment.id);

      return {
        ...attachment,
        status: { type: "complete" },
        content: [
          {
            type: "image",
            image: url,
          },
        ],
      };
    }

    const dataUrl = await readAsDataURL(attachment.file);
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
    };
  }

  public async remove(attachment: PendingAttachment): Promise<void> {
    offloadedImageUrls.delete(attachment.id);
  }
}
