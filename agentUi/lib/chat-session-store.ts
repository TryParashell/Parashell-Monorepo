import { create } from "zustand";

import {
  apiDeleteChat,
  apiListChats,
  apiUpdateChat,
  apiUpsertChat,
} from "./chat-api";
import { useErrorToastStore } from "./error-toast-store";
import { DEFAULT_ICON_NAME } from "./phosphor-icon";
import type { ChatSession } from "./chat-types";

export type { ChatSession } from "./chat-types";

export const DEFAULT_NEW_CHAT_NAME = "New chat";

type ChatSessionStore = {
  sessions: Record<string, ChatSession>;
  activeId: string | null;
  hydrated: boolean;
  hydrate: () => Promise<void>;
  createSession: (data: { name: string; icon: string }) => string;
  ensureActiveSession: () => string;
  setActiveId: (id: string | null) => void;
  renameSession: (id: string, name: string) => void;
  setSessionTitle: (id: string, name: string, icon: string) => boolean;
  toggleStarred: (id: string) => void;
  setArchived: (id: string, archived: boolean) => void;
  deleteSession: (id: string) => void;
  touchSession: (id: string) => void;
  getActive: () => ChatSession | null;
};

const pendingPersist = new Map<string, Promise<unknown>>();
const titledSessions = new Set<string>();

export function whenChatPersisted(id: string): Promise<unknown> {
  return pendingPersist.get(id) ?? Promise.resolve();
}

function makeId(): string {
  if (
    typeof crypto !== "undefined" &&
    typeof crypto.randomUUID === "function"
  ) {
    return crypto.randomUUID();
  }
  return `chat_${Date.now().toString(36)}_${Math.random()
    .toString(36)
    .slice(2, 10)}`;
}

function reportError(err: unknown): void {
  useErrorToastStore
    .getState()
    .pushError(err instanceof Error ? err : new Error(String(err)));
}

let hydrationPromise: Promise<void> | null = null;

export const useChatSessionStore = create<ChatSessionStore>()((set, get) => ({
  sessions: {},
  activeId: null,
  hydrated: false,

  hydrate: async () => {
    if (hydrationPromise) return hydrationPromise;
    hydrationPromise = apiListChats()
      .then((chats) => {
        const sessions: Record<string, ChatSession> = {};
        for (const chat of chats) {
          sessions[chat.id] = chat;
        }
        set({ sessions, hydrated: true });
      })
      .catch((err) => {
        set({ hydrated: true });
        reportError(err);
      })
      .finally(() => {
        hydrationPromise = null;
      });
    return hydrationPromise;
  },

  createSession: ({ name, icon }) => {
    const id = makeId();
    const now = Date.now();
    const session: ChatSession = {
      id,
      name,
      icon,
      starred: false,
      archived: false,
      createdAt: now,
      updatedAt: now,
    };
    set((state) => ({
      sessions: { ...state.sessions, [id]: session },
      activeId: id,
    }));
    const persist = apiUpsertChat({ id, name, icon }).catch(reportError);
    pendingPersist.set(id, persist);
    void persist.finally(() => {
      if (pendingPersist.get(id) === persist) {
        pendingPersist.delete(id);
      }
    });
    return id;
  },

  ensureActiveSession: () => {
    const existing = get().activeId;
    if (existing !== null) return existing;
    return get().createSession({
      name: DEFAULT_NEW_CHAT_NAME,
      icon: DEFAULT_ICON_NAME,
    });
  },

  setActiveId: (id) => set({ activeId: id }),

  renameSession: (id, name) => {
    let changed = false;
    set((state) => {
      const session = state.sessions[id];
      if (!session) return state;
      changed = true;
      return {
        sessions: {
          ...state.sessions,
          [id]: { ...session, name, updatedAt: Date.now() },
        },
      };
    });
    if (changed) {
      apiUpdateChat(id, { name }).catch(reportError);
    }
  },

  setSessionTitle: (id, name, icon) => {
    if (titledSessions.has(id)) return false;
    let changed = false;
    set((state) => {
      const session = state.sessions[id];
      if (!session) return state;
      changed = true;
      return {
        sessions: {
          ...state.sessions,
          [id]: { ...session, name, icon, updatedAt: Date.now() },
        },
      };
    });
    if (!changed) return false;
    titledSessions.add(id);
    apiUpdateChat(id, { name, icon }).catch(reportError);
    return true;
  },

  toggleStarred: (id) => {
    let next: boolean | null = null;
    set((state) => {
      const session = state.sessions[id];
      if (!session) return state;
      next = !session.starred;
      return {
        sessions: {
          ...state.sessions,
          [id]: { ...session, starred: next },
        },
      };
    });
    if (next !== null) {
      apiUpdateChat(id, { starred: next }).catch(reportError);
    }
  },

  setArchived: (id, archived) => {
    let changed = false;
    set((state) => {
      const session = state.sessions[id];
      if (!session) return state;
      changed = true;
      return {
        sessions: {
          ...state.sessions,
          [id]: { ...session, archived, updatedAt: Date.now() },
        },
        activeId: archived && state.activeId === id ? null : state.activeId,
      };
    });
    if (changed) {
      apiUpdateChat(id, { archived }).catch(reportError);
    }
  },

  deleteSession: (id) => {
    let existed = false;
    set((state) => {
      if (!state.sessions[id]) return state;
      existed = true;
      const sessions = { ...state.sessions };
      delete sessions[id];
      return {
        sessions,
        activeId: state.activeId === id ? null : state.activeId,
      };
    });
    if (existed) {
      titledSessions.delete(id);
      pendingPersist.delete(id);
      apiDeleteChat(id).catch(reportError);
    }
  },

  touchSession: (id) =>
    set((state) => {
      const session = state.sessions[id];
      if (!session) return state;
      return {
        sessions: {
          ...state.sessions,
          [id]: { ...session, updatedAt: Date.now() },
        },
      };
    }),

  getActive: () => {
    const { activeId, sessions } = get();
    if (!activeId) return null;
    return sessions[activeId] ?? null;
  },
}));
