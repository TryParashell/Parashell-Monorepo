import { create } from "zustand";
import type { AssistantRuntime } from "@assistant-ui/react";

import { useErrorToastStore } from "@/lib/error-toast-store";
import { useSubagentPanelStore } from "@/lib/subagents/panel-store";
import {
  latestAssistantText,
  transcriptsEqual,
} from "@/lib/subagents/transcript";
import {
  apiInjectSubagentContext,
  apiKillSubagent,
  apiListSubagents,
  apiSpawnSubagent,
  apiUpdateSubagent,
} from "@/lib/subagents/api";
import type {
  SubagentRecord,
  SubagentSpawnInput,
  SubagentStatus,
  SubagentTranscriptEntry,
} from "@/lib/subagents/types";
import { isTerminalStatus } from "@/lib/subagents/types";

export type {
  SubagentThoughtPart,
  SubagentTranscriptEntry,
} from "@/lib/subagents/types";

export type SubagentView = SubagentRecord & {
  transcript: SubagentTranscriptEntry[];
  latestText: string;
  isStreaming: boolean;
};

type RuntimeHandle = {
  runtime: AssistantRuntime;
  cancel: () => void;
};

type SubagentStore = {
  subagents: Record<string, SubagentView>;
  runtimes: Record<string, RuntimeHandle>;
  order: string[];
  hydratedChatId: string | null;
  hydrate: (chatId: string) => Promise<void>;
  registerRecord: (record: SubagentRecord) => void;
  registerRuntime: (id: string, handle: RuntimeHandle) => void;
  unregisterRuntime: (id: string) => void;
  updateTranscript: (
    id: string,
    transcript: SubagentTranscriptEntry[],
    isStreaming: boolean,
  ) => void;
  setStatus: (id: string, status: SubagentStatus) => void;
  setSummary: (id: string, summary: string) => void;
  setError: (id: string, error: string) => void;
  spawn: (input: SubagentSpawnInput) => Promise<SubagentRecord>;
  kill: (id: string) => Promise<void>;
  inject: (id: string, content: string) => Promise<void>;
  get: (id: string) => SubagentView | null;
  listForChat: (chatId: string) => SubagentView[];
};

function reportError(err: unknown): void {
  useErrorToastStore
    .getState()
    .pushError(err instanceof Error ? err : new Error(String(err)));
}

function toView(record: SubagentRecord): SubagentView {
  return {
    ...record,
    transcript: [],
    latestText: record.summary ?? "",
    isStreaming: false,
  };
}

function collectLocalDescendantIds(
  subagents: Record<string, SubagentView>,
  rootId: string,
): string[] {
  const childrenByParent = new Map<string, string[]>();
  for (const view of Object.values(subagents)) {
    if (!view.parentSubagentId) continue;
    const list = childrenByParent.get(view.parentSubagentId) ?? [];
    list.push(view.id);
    childrenByParent.set(view.parentSubagentId, list);
  }
  const result: string[] = [];
  const seen = new Set<string>([rootId]);
  const queue = [...(childrenByParent.get(rootId) ?? [])];
  while (queue.length > 0) {
    const current = queue.shift() as string;
    if (seen.has(current)) continue;
    seen.add(current);
    result.push(current);
    queue.push(...(childrenByParent.get(current) ?? []));
  }
  return result;
}

export const useSubagentStore = create<SubagentStore>((set, get) => ({
  subagents: {},
  runtimes: {},
  order: [],
  hydratedChatId: null,

  hydrate: async (chatId) => {
    try {
      const records = await apiListSubagents(chatId);
      set((state) => {
        const subagents = { ...state.subagents };
        const order = [...state.order];
        const seen = new Set(order);
        for (const record of records) {
          const existing = subagents[record.id];
          subagents[record.id] = existing
            ? { ...existing, ...record }
            : toView(record);
          if (!seen.has(record.id)) {
            seen.add(record.id);
            order.push(record.id);
          }
        }
        return { subagents, order, hydratedChatId: chatId };
      });
    } catch (err) {
      reportError(err);
    }
  },

  registerRecord: (record) => {
    set((state) => {
      const existing = state.subagents[record.id];
      const subagents = {
        ...state.subagents,
        [record.id]: existing ? { ...existing, ...record } : toView(record),
      };
      const order = state.order.includes(record.id)
        ? state.order
        : [...state.order, record.id];
      return { subagents, order };
    });
  },

  registerRuntime: (id, handle) => {
    set((state) => ({ runtimes: { ...state.runtimes, [id]: handle } }));
  },

  unregisterRuntime: (id) => {
    set((state) => {
      const runtimes = { ...state.runtimes };
      delete runtimes[id];
      return { runtimes };
    });
  },

  updateTranscript: (id, transcript, isStreaming) => {
    set((state) => {
      const existing = state.subagents[id];
      if (!existing) return state;
      if (
        existing.isStreaming === isStreaming &&
        transcriptsEqual(existing.transcript, transcript)
      ) {
        return state;
      }
      return {
        subagents: {
          ...state.subagents,
          [id]: {
            ...existing,
            transcript,
            isStreaming,
            latestText: latestAssistantText(transcript) || existing.latestText,
          },
        },
      };
    });
  },

  setStatus: (id, status) => {
    const existing = get().subagents[id];
    if (!existing || existing.status === status) return;
    set((state) => {
      const current = state.subagents[id];
      if (!current) return state;
      return {
        subagents: {
          ...state.subagents,
          [id]: { ...current, status, updatedAt: Date.now() },
        },
      };
    });
    apiUpdateSubagent(id, { status }).catch(reportError);
  },

  setSummary: (id, summary) => {
    set((state) => {
      const current = state.subagents[id];
      if (!current) return state;
      return {
        subagents: {
          ...state.subagents,
          [id]: { ...current, summary, updatedAt: Date.now() },
        },
      };
    });
    apiUpdateSubagent(id, { summary }).catch(reportError);
  },

  setError: (id, error) => {
    set((state) => {
      const current = state.subagents[id];
      if (!current) return state;
      return {
        subagents: {
          ...state.subagents,
          [id]: {
            ...current,
            error,
            status: "failed",
            updatedAt: Date.now(),
          },
        },
      };
    });
    apiUpdateSubagent(id, { status: "failed", error }).catch(reportError);
  },

  spawn: async (input) => {
    const record = await apiSpawnSubagent(input);
    get().registerRecord(record);
    useSubagentPanelStore.getState().show();
    return record;
  },

  kill: async (id) => {
    const descendantIds = collectLocalDescendantIds(get().subagents, id);
    const affectedIds = [id, ...descendantIds];
    for (const affectedId of affectedIds) {
      const handle = get().runtimes[affectedId];
      if (handle) handle.cancel();
    }
    try {
      const result = await apiKillSubagent(id);
      if (result) {
        for (const record of result.killed) {
          get().registerRecord(record);
        }
      }
    } catch (err) {
      reportError(err);
    } finally {
      set((state) => {
        const subagents = { ...state.subagents };
        let changed = false;
        for (const affectedId of affectedIds) {
          const current = subagents[affectedId];
          if (current && !isTerminalStatus(current.status)) {
            subagents[affectedId] = {
              ...current,
              status: "killed",
              isStreaming: false,
              updatedAt: Date.now(),
            };
            changed = true;
          }
        }
        return changed ? { subagents } : state;
      });
    }
  },

  inject: async (id, content) => {
    await apiInjectSubagentContext(id, content);
  },

  get: (id) => get().subagents[id] ?? null,

  listForChat: (chatId) =>
    get()
      .order.map((id) => get().subagents[id])
      .filter(
        (view): view is SubagentView =>
          view !== undefined && view.chatId === chatId,
      ),
}));

export function subagentIsActive(view: SubagentView): boolean {
  return !isTerminalStatus(view.status);
}
