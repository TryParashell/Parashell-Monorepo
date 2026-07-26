import type { ExportedMessageRepository } from "@assistant-ui/react";

import { useAuthStore } from "@/lib/auth/auth-store";
import { uiRepositoryToExported } from "@/lib/ui-message-to-thread";
import type {
  StoredSubagentMessage,
  SubagentPatch,
  SubagentRecord,
  SubagentSpawnInput,
  SubagentTranscript,
} from "@/lib/subagents/types";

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

export async function apiListSubagents(
  chatId: string,
): Promise<SubagentRecord[]> {
  const response = await fetch(
    `/api/subagents?chatId=${encodeURIComponent(chatId)}`,
    { method: "GET", headers: authHeaders(), cache: "no-store" },
  );
  if (!response.ok) {
    throw new Error(await readError(response, "Failed to load subagents."));
  }
  const body = (await response.json()) as { subagents?: SubagentRecord[] };
  return body.subagents ?? [];
}

export async function apiSpawnSubagent(
  input: SubagentSpawnInput,
): Promise<SubagentRecord> {
  const response = await fetch("/api/subagents", {
    method: "POST",
    headers: authHeaders(),
    body: JSON.stringify(input),
  });
  if (!response.ok) {
    throw new Error(await readError(response, "Failed to spawn subagent."));
  }
  const body = (await response.json()) as { subagent: SubagentRecord };
  return body.subagent;
}

export async function apiGetSubagent(
  id: string,
): Promise<SubagentRecord | null> {
  const response = await fetch(`/api/subagents/${encodeURIComponent(id)}`, {
    method: "GET",
    headers: authHeaders(),
    cache: "no-store",
  });
  if (response.status === 404) {
    return null;
  }
  if (!response.ok) {
    throw new Error(await readError(response, "Failed to load subagent."));
  }
  const body = (await response.json()) as { subagent: SubagentRecord };
  return body.subagent;
}

export async function apiUpdateSubagent(
  id: string,
  patch: SubagentPatch,
): Promise<SubagentRecord | null> {
  const response = await fetch(`/api/subagents/${encodeURIComponent(id)}`, {
    method: "PATCH",
    headers: authHeaders(),
    body: JSON.stringify(patch),
  });
  if (response.status === 404) {
    return null;
  }
  if (!response.ok) {
    throw new Error(await readError(response, "Failed to update subagent."));
  }
  const body = (await response.json()) as { subagent: SubagentRecord };
  return body.subagent;
}

export type KillSubagentResult = {
  subagent: SubagentRecord;
  killed: SubagentRecord[];
};

export async function apiKillSubagent(
  id: string,
): Promise<KillSubagentResult | null> {
  const response = await fetch(`/api/subagents/${encodeURIComponent(id)}`, {
    method: "DELETE",
    headers: authHeaders(),
  });
  if (response.status === 404) {
    return null;
  }
  if (!response.ok) {
    throw new Error(await readError(response, "Failed to stop subagent."));
  }
  const body = (await response.json()) as {
    subagent: SubagentRecord;
    killed?: SubagentRecord[];
  };
  return {
    subagent: body.subagent,
    killed: Array.isArray(body.killed) ? body.killed : [body.subagent],
  };
}

export async function apiInjectSubagentContext(
  id: string,
  content: string,
): Promise<StoredSubagentMessage> {
  const response = await fetch(
    `/api/subagents/${encodeURIComponent(id)}/inject`,
    {
      method: "POST",
      headers: authHeaders(),
      body: JSON.stringify({ content }),
    },
  );
  if (!response.ok) {
    throw new Error(await readError(response, "Failed to inject context."));
  }
  const body = (await response.json()) as { injected: StoredSubagentMessage };
  return body.injected;
}

export async function apiGetSubagentTranscript(id: string): Promise<{
  transcript: SubagentTranscript;
  exported: ExportedMessageRepository;
} | null> {
  const response = await fetch(
    `/api/subagents/${encodeURIComponent(id)}/messages`,
    { method: "GET", headers: authHeaders(), cache: "no-store" },
  );
  if (response.status === 404) {
    return null;
  }
  if (!response.ok) {
    throw new Error(await readError(response, "Failed to load transcript."));
  }
  const transcript = (await response.json()) as SubagentTranscript;
  const exported = uiRepositoryToExported({
    headId: transcript.headId ?? null,
    messages: Array.isArray(transcript.messages) ? transcript.messages : [],
  });
  return { transcript, exported };
}
