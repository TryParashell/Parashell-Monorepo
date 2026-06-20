"use client";

import * as React from "react";
import type { AssistantRuntime } from "@assistant-ui/react";

import { useChatSessionStore } from "./chat-session-store";

let restoring = false;

const SAVE_DEBOUNCE_MS = 500;

function saveActive(runtime: AssistantRuntime): void {
  const { activeId, saveRepository } = useChatSessionStore.getState();
  if (!activeId) return;
  try {
    saveRepository(activeId, runtime.thread.export());
  } catch {
    return;
  }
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

export function useChatSessionSaver(runtime: AssistantRuntime): void {
  React.useEffect(() => {
    let timer: ReturnType<typeof setTimeout> | null = null;
    let pending = false;

    const flush = () => {
      if (timer) {
        clearTimeout(timer);
        timer = null;
      }
      if (!pending) return;
      pending = false;
      saveActive(runtime);
    };

    const onChange = () => {
      if (restoring) return;
      pending = true;
      if (timer) clearTimeout(timer);
      timer = setTimeout(() => {
        timer = null;
        flush();
      }, SAVE_DEBOUNCE_MS);
    };

    const unsubscribe = runtime.thread.subscribe(onChange);
    return () => {
      unsubscribe();
      flush();
    };
  }, [runtime]);
}

export function openChatSession(runtime: AssistantRuntime, id: string): void {
  const store = useChatSessionStore.getState();
  const target = store.sessions[id];
  if (!target) return;

  if (store.activeId && store.activeId !== id) {
    saveActive(runtime);
  }

  withRestore(() => {
    store.setArchived(id, false);
    store.setActiveId(id);
    if (target.repository) {
      runtime.thread.import(target.repository);
    } else {
      runtime.thread.reset();
    }
  });
}

export function startNewChat(runtime: AssistantRuntime): void {
  const store = useChatSessionStore.getState();
  if (store.activeId) {
    saveActive(runtime);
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
