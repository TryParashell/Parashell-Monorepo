import type {
  AttachmentAdapter,
  CompleteAttachment,
  PendingAttachment,
} from "@assistant-ui/react";

import { useAuthStore } from "@/lib/auth/auth-store";
import { useErrorToastStore } from "@/lib/error-toast-store";

const MAX_ATTACHMENT_MB = 5;
const MAX_ATTACHMENT_BYTES = MAX_ATTACHMENT_MB * 1024 * 1024;

const IMAGE_TYPES = ["image/jpeg", "image/png", "image/gif", "image/webp"];
const SUPPORTED_IMAGE_LABEL = "JPEG, PNG, GIF, or WebP";

const offloadedImageUrls = new Map<string, string>();

class AttachmentUploadError extends Error {
  public readonly title: string;

  constructor(title: string, message: string) {
    super(message);
    this.name = "AttachmentUploadError";
    this.title = title;
  }
}

function reportUploadError(error: unknown): void {
  const store = useErrorToastStore.getState();
  if (error instanceof AttachmentUploadError) {
    store.pushMessage(error.title, error.message);
  } else {
    store.pushError(error);
  }
}

async function readErrorDetail(response: Response): Promise<string | null> {
  try {
    const parsed = (await response.json()) as {
      error?: unknown;
      detail?: unknown;
    };
    if (typeof parsed.error === "string" && parsed.error.length > 0) {
      return parsed.error;
    }
    if (typeof parsed.detail === "string" && parsed.detail.length > 0) {
      return parsed.detail;
    }
  } catch {
    return null;
  }
  return null;
}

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
    throw new AttachmentUploadError(
      "Image upload failed",
      `Couldn't reach the upload service: ${
        err instanceof Error ? err.message : String(err)
      }`,
    );
  }

  if (!response.ok) {
    const detail = await readErrorDetail(response);
    if (response.status === 413) {
      throw new AttachmentUploadError(
        "Image too large",
        `That image is too large to upload. Keep images under ${MAX_ATTACHMENT_MB} MB, or reduce the resolution and try again.`,
      );
    }
    if (response.status === 415) {
      throw new AttachmentUploadError(
        "Unsupported image format",
        `That image format isn't supported. Use ${SUPPORTED_IMAGE_LABEL}.`,
      );
    }
    throw new AttachmentUploadError(
      "Image upload failed",
      detail ?? `The upload failed (status ${response.status}).`,
    );
  }

  const parsed = (await response.json()) as { url?: unknown };
  if (typeof parsed.url !== "string" || parsed.url.length === 0) {
    throw new AttachmentUploadError(
      "Image upload failed",
      "The upload service did not return an image URL.",
    );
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
    try {
      if (file.size > MAX_ATTACHMENT_BYTES) {
        throw new AttachmentUploadError(
          "Attachment too large",
          `"${file.name}" is ${(file.size / (1024 * 1024)).toFixed(
            1,
          )} MB. The maximum attachment size is ${MAX_ATTACHMENT_MB} MB.`,
        );
      }

      if (file.type.startsWith("image/") && !IMAGE_TYPES.includes(file.type)) {
        throw new AttachmentUploadError(
          "Unsupported image format",
          `"${file.name}" is ${
            file.type || "an unknown image format"
          }. Use ${SUPPORTED_IMAGE_LABEL}.`,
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
    } catch (error) {
      reportUploadError(error);
      throw error;
    }
  }

  public async send(
    attachment: PendingAttachment,
  ): Promise<CompleteAttachment> {
    try {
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
    } catch (error) {
      reportUploadError(error);
      throw error;
    }
  }

  public async remove(attachment: PendingAttachment): Promise<void> {
    offloadedImageUrls.delete(attachment.id);
  }
}
