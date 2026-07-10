"use client";

import * as React from "react";
import type {
  AssistantRuntime,
  ExportedMessageRepository,
} from "@assistant-ui/react";

import { useChatSessionStore, whenChatPersisted } from "./chat-session-store";
import { apiGetMessages, apiSaveMessages } from "./chat-api";
import { useErrorToastStore } from "./error-toast-store";
import { useAuthStore } from "./auth/auth-store";

const IDLE_FLUSH_DELAY_MS = 800;

let restoring = false;

function reportError(err: unknown): void {
  useErrorToastStore
    .getState()
    .pushError(err instanceof Error ? err : new Error(String(err)));
}

function exportRepository(
  runtime: AssistantRuntime,
): ExportedMessageRepository | null {
  try {
    return runtime.thread.export();
  } catch {
    return null;
  }
}

async function flushActive(runtime: AssistantRuntime): Promise<void> {
  const { activeId, touchSession } = useChatSessionStore.getState();
  if (!activeId) return;
  const repository = exportRepository(runtime);
  if (!repository) return;
  touchSession(activeId);
  try {
    await whenChatPersisted(activeId);
    await apiSaveMessages(activeId, repository);
  } catch (err) {
    reportError(err);
  }
}

function hasPersistableContent(runtime: AssistantRuntime): boolean {
  const repository = exportRepository(runtime);
  return repository !== null && repository.messages.length > 0;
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

export function useChatSessionSaver(runtime: AssistantRuntime): void {
  React.useEffect(() => {
    let previousRunning = runtime.thread.getState().isRunning;
    let idleTimer: ReturnType<typeof setTimeout> | null = null;

    const flush = () => {
      void flushActive(runtime);
    };

    const clearIdleTimer = () => {
      if (idleTimer !== null) {
        clearTimeout(idleTimer);
        idleTimer = null;
      }
    };

    const scheduleIdleFlush = () => {
      clearIdleTimer();
      idleTimer = setTimeout(() => {
        idleTimer = null;
        flush();
      }, IDLE_FLUSH_DELAY_MS);
    };

    const onChange = () => {
      if (restoring) return;
      const running = runtime.thread.getState().isRunning;
      const wasRunning = previousRunning;
      previousRunning = running;

      if (running !== wasRunning) {
        clearIdleTimer();
        if (running) {
          const store = useChatSessionStore.getState();
          if (store.activeId === null && hasPersistableContent(runtime)) {
            store.ensureActiveSession();
          }
        }
        flush();
        return;
      }
      if (running) return;
      scheduleIdleFlush();
    };

    const onPageHide = () => {
      clearIdleTimer();
      flush();
    };

    const onVisibilityChange = () => {
      if (document.hidden) onPageHide();
    };

    const unsubscribe = runtime.thread.subscribe(onChange);
    window.addEventListener("pagehide", onPageHide);
    document.addEventListener("visibilitychange", onVisibilityChange);

    return () => {
      window.removeEventListener("pagehide", onPageHide);
      document.removeEventListener("visibilitychange", onVisibilityChange);
      clearIdleTimer();
      flush();
      unsubscribe();
    };
  }, [runtime]);
}

export async function openChatSession(
  runtime: AssistantRuntime,
  id: string,
): Promise<void> {
  const store = useChatSessionStore.getState();
  const target = store.sessions[id];
  if (!target) return;

  if (store.activeId && store.activeId !== id) {
    await flushActive(runtime);
  }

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

export async function startNewChat(runtime: AssistantRuntime): Promise<void> {
  const store = useChatSessionStore.getState();
  if (store.activeId) {
    await flushActive(runtime);
  }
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

export async function archiveChatSession(
  runtime: AssistantRuntime,
  id: string,
): Promise<void> {
  const store = useChatSessionStore.getState();
  const wasActive = store.activeId === id;
  if (wasActive) {
    await flushActive(runtime);
  }
  store.setArchived(id, true);
  if (wasActive) {
    withRestore(() => {
      runtime.thread.reset();
    });
  }
}
