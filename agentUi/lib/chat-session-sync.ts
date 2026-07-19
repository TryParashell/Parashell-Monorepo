"use client";

import * as React from "react";
import type {
  AssistantRuntime,
  ExportedMessageRepository,
} from "@assistant-ui/react";

import { useChatSessionStore } from "./chat-session-store";
import { apiGetMessages } from "./chat-api";
import { useErrorToastStore } from "./error-toast-store";
import { useAuthStore } from "./auth/auth-store";
import { clearPendingResumableStream } from "./resumable-client";

let restoring = false;

function reportError(err: unknown): void {
  useErrorToastStore
    .getState()
    .pushError(err instanceof Error ? err : new Error(String(err)));
}

function withRestore(action: () => void): void {
  restoring = true;
  try {
    action();
  } finally {
    queueMicrotask(() => {
      restoring = false;
    });
  }
}

export function isRestoring(): boolean {
  return restoring;
}

export function useChatSessionHydration(): void {
  React.useEffect(() => {
    const maybeHydrate = (status: string) => {
      if (status !== "authenticated") return;
      const store = useChatSessionStore.getState();
      if (!store.hydrated) {
        void store.hydrate();
      }
    };

    maybeHydrate(useAuthStore.getState().status);
    return useAuthStore.subscribe((state) => maybeHydrate(state.status));
  }, []);
}

export async function openChatSession(
  runtime: AssistantRuntime,
  id: string,
): Promise<void> {
  const store = useChatSessionStore.getState();
  const target = store.sessions[id];
  if (!target) return;

  let repository: ExportedMessageRepository | null = null;
  try {
    repository = await apiGetMessages(id);
  } catch (err) {
    reportError(err);
  }

  withRestore(() => {
    store.setArchived(id, false);
    store.setActiveId(id);
    if (repository) {
      runtime.thread.import(repository);
    } else {
      runtime.thread.reset();
    }
  });
}

export function startNewChat(runtime: AssistantRuntime): void {
  const store = useChatSessionStore.getState();
  clearPendingResumableStream();
  withRestore(() => {
    store.setActiveId(null);
    runtime.thread.reset();
  });
}

export function deleteChatSession(runtime: AssistantRuntime, id: string): void {
  const store = useChatSessionStore.getState();
  const wasActive = store.activeId === id;
  store.deleteSession(id);
  if (wasActive) {
    withRestore(() => {
      runtime.thread.reset();
    });
  }
}

export function archiveChatSession(
  runtime: AssistantRuntime,
  id: string,
): void {
  const store = useChatSessionStore.getState();
  const wasActive = store.activeId === id;
  store.setArchived(id, true);
  if (wasActive) {
    withRestore(() => {
      runtime.thread.reset();
    });
  }
}
