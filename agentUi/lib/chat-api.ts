import type { ExportedMessageRepository } from "@assistant-ui/react";

import { useAuthStore } from "@/lib/auth/auth-store";
import type {
  ChatSession,
  ChatSessionInput,
  ChatSessionPatch,
} from "@/lib/chat-types";

function authHeaders(): Record<string, string> {
  const headers: Record<string, string> = {
    "content-type": "application/json",
  };
  const token = useAuthStore.getState().getAccessToken();
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }
  return headers;
}

async function readError(
  response: Response,
  fallback: string,
): Promise<string> {
  try {
    const body = (await response.json()) as { error?: unknown };
    if (typeof body.error === "string" && body.error.length > 0) {
      return body.error;
    }
  } catch {
    return fallback;
  }
  return fallback;
}

function reviveRepository(
  repository: ExportedMessageRepository,
): ExportedMessageRepository {
  return {
    headId: repository.headId ?? null,
    messages: repository.messages.map((item) => {
      const message = item.message;
      const createdAt = (message as { createdAt?: unknown }).createdAt;
      const revived =
        typeof createdAt === "string"
          ? { ...message, createdAt: new Date(createdAt) }
          : message;
      return { ...item, message: revived };
    }),
  };
}

export async function apiListChats(): Promise<ChatSession[]> {
  const response = await fetch("/api/chats", {
    method: "GET",
    headers: authHeaders(),
    cache: "no-store",
  });
  if (!response.ok) {
    throw new Error(await readError(response, "Failed to load chats."));
  }
  const body = (await response.json()) as { chats?: ChatSession[] };
  return body.chats ?? [];
}

export async function apiUpsertChat(
  input: ChatSessionInput,
): Promise<ChatSession | null> {
  const response = await fetch("/api/chats", {
    method: "POST",
    headers: authHeaders(),
    body: JSON.stringify(input),
  });
  if (!response.ok) {
    throw new Error(await readError(response, "Failed to save chat."));
  }
  const body = (await response.json()) as { chat?: ChatSession };
  return body.chat ?? null;
}

export async function apiUpdateChat(
  id: string,
  patch: ChatSessionPatch,
): Promise<ChatSession | null> {
  const response = await fetch(`/api/chats/${encodeURIComponent(id)}`, {
    method: "PATCH",
    headers: authHeaders(),
    body: JSON.stringify(patch),
  });
  if (response.status === 404) {
    return null;
  }
  if (!response.ok) {
    throw new Error(await readError(response, "Failed to update chat."));
  }
  const body = (await response.json()) as { chat?: ChatSession };
  return body.chat ?? null;
}

export async function apiDeleteChat(id: string): Promise<void> {
  const response = await fetch(`/api/chats/${encodeURIComponent(id)}`, {
    method: "DELETE",
    headers: authHeaders(),
  });
  if (!response.ok && response.status !== 404) {
    throw new Error(await readError(response, "Failed to delete chat."));
  }
}

export async function apiGetMessages(
  id: string,
): Promise<ExportedMessageRepository | null> {
  const response = await fetch(
    `/api/chats/${encodeURIComponent(id)}/messages`,
    {
      method: "GET",
      headers: authHeaders(),
      cache: "no-store",
    },
  );
  if (response.status === 404) {
    return null;
  }
  if (!response.ok) {
    throw new Error(await readError(response, "Failed to load messages."));
  }
  const body = (await response.json()) as {
    repository?: ExportedMessageRepository;
  };
  return body.repository ? reviveRepository(body.repository) : null;
}

export async function apiSaveMessages(
  id: string,
  repository: ExportedMessageRepository,
): Promise<void> {
  const response = await fetch(
    `/api/chats/${encodeURIComponent(id)}/messages`,
    {
      method: "PUT",
      headers: authHeaders(),
      body: JSON.stringify({ repository }),
    },
  );
  if (!response.ok && response.status !== 404) {
    throw new Error(await readError(response, "Failed to save messages."));
  }
}
