"use client";

import * as React from "react";
import type {
  AssistantRuntime,
  ModelContext,
  ModelContextProvider,
} from "@assistant-ui/react";

import { useSelectionStore, type SelectionEntry } from "@/lib/selection-store";

const POLL_INTERVAL_MS = 1000;

export function buildSelectionSystemText(entries: SelectionEntry[]): string {
  if (entries.length === 0) {
    return "Live Parashell selection: the user currently has nothing selected in the viewport.";
  }
  const lines = entries.map((entry) => {
    const sub =
      entry.subElements.length > 0 ? ` (${entry.subElements.join(", ")})` : "";
    const type = entry.typeId ? ` [${entry.typeId}]` : "";
    const label =
      entry.label && entry.label !== entry.name ? ` "${entry.label}"` : "";
    return `- ${entry.document}::${entry.name}${label}${type}${sub}`;
  });
  return [
    'Live Parashell selection — the user currently has these item(s) selected in the viewport. When the user says "this", "that", "the selection", or "the selected ...", resolve it to these exact items. Call get_object(document, name) for full details.',
    ...lines,
  ].join("\n");
}

class SelectionModelContextProvider implements ModelContextProvider {
  private system: string | undefined = undefined;
  private readonly subscribers = new Set<() => void>();

  getModelContext(): ModelContext {
    return this.system ? { system: this.system } : {};
  }

  subscribe(callback: () => void): () => void {
    this.subscribers.add(callback);
    return () => {
      this.subscribers.delete(callback);
    };
  }

  setSystem(next: string | undefined): void {
    if (next === this.system) return;
    this.system = next;
    for (const subscriber of this.subscribers) subscriber();
  }
}

export function useSelectionContext(runtime: AssistantRuntime): void {
  React.useEffect(() => {
    const provider = new SelectionModelContextProvider();
    const unregister = runtime.registerModelContextProvider(provider);

    const sync = () => {
      const { entries, status } = useSelectionStore.getState();
      provider.setSystem(
        status === "ready" ? buildSelectionSystemText(entries) : undefined,
      );
    };

    const unsubscribe = useSelectionStore.subscribe(sync);
    sync();

    const poll = () => {
      if (typeof document !== "undefined" && document.hidden) return;
      void useSelectionStore.getState().refresh();
    };

    poll();
    const timer = window.setInterval(poll, POLL_INTERVAL_MS);

    const handleVisibility = () => {
      if (!document.hidden) poll();
    };
    document.addEventListener("visibilitychange", handleVisibility);

    return () => {
      window.clearInterval(timer);
      document.removeEventListener("visibilitychange", handleVisibility);
      unsubscribe();
      unregister();
    };
  }, [runtime]);
}
