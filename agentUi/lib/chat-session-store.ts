import { create } from "zustand";

import {
  apiDeleteChat,
  apiListChats,
  apiUpdateChat,
  apiUpsertChat,
} from "./chat-api";
import { useErrorToastStore } from "./error-toast-store";
import type { ChatSession } from "./chat-types";

export type { ChatSession } from "./chat-types";

type ChatSessionStore = {
  sessions: Record<string, ChatSession>;
  activeId: string | null;
  hydrated: boolean;
  hydrate: () => Promise<void>;
  createSession: (data: { name: string; icon: string }) => string;
  setActiveId: (id: string | null) => void;
  renameSession: (id: string, name: string) => void;
  toggleStarred: (id: string) => void;
  setArchived: (id: string, archived: boolean) => void;
  deleteSession: (id: string) => void;
  touchSession: (id: string) => void;
  getActive: () => ChatSession | null;
};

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
    apiUpsertChat({ id, name, icon }).catch(reportError);
    return id;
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
