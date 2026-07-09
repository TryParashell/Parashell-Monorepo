import { create } from "zustand";
import { persist, createJSONStorage } from "zustand/middleware";

import type { ExportedMessageRepository } from "@assistant-ui/react";

import { putRepository } from "./chat-repository-store";

export type ChatSession = {
  id: string;
  name: string;
  icon: string;
  starred: boolean;
  archived: boolean;
  createdAt: number;
  updatedAt: number;
};

type ChatSessionStore = {
  sessions: Record<string, ChatSession>;
  order: string[];
  activeId: string | null;
  hydrated: boolean;
  createSession: (data: { name: string; icon: string }) => string;
  setActiveId: (id: string | null) => void;
  renameSession: (id: string, name: string) => void;
  toggleStarred: (id: string) => void;
  setArchived: (id: string, archived: boolean) => void;
  deleteSession: (id: string) => void;
  touchSession: (id: string) => void;
  getActive: () => ChatSession | null;
  setHydrated: () => void;
};

type LegacyChatSession = ChatSession & {
  repository?: ExportedMessageRepository | null;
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

export const useChatSessionStore = create<ChatSessionStore>()(
  persist(
    (set, get) => ({
      sessions: {},
      order: [],
      activeId: null,
      hydrated: false,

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
          order: [id, ...state.order.filter((existing) => existing !== id)],
          activeId: id,
        }));
        return id;
      },

      setActiveId: (id) => set({ activeId: id }),

      renameSession: (id, name) =>
        set((state) => {
          const session = state.sessions[id];
          if (!session) return state;
          return {
            sessions: {
              ...state.sessions,
              [id]: { ...session, name, updatedAt: Date.now() },
            },
          };
        }),

      toggleStarred: (id) =>
        set((state) => {
          const session = state.sessions[id];
          if (!session) return state;
          return {
            sessions: {
              ...state.sessions,
              [id]: { ...session, starred: !session.starred },
            },
          };
        }),

      setArchived: (id, archived) =>
        set((state) => {
          const session = state.sessions[id];
          if (!session) return state;
          return {
            sessions: {
              ...state.sessions,
              [id]: { ...session, archived, updatedAt: Date.now() },
            },
            activeId: archived && state.activeId === id ? null : state.activeId,
          };
        }),

      deleteSession: (id) =>
        set((state) => {
          if (!state.sessions[id]) return state;
          const sessions = { ...state.sessions };
          delete sessions[id];
          return {
            sessions,
            order: state.order.filter((existing) => existing !== id),
            activeId: state.activeId === id ? null : state.activeId,
          };
        }),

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

      setHydrated: () => set({ hydrated: true }),
    }),
    {
      name: "parashell-chat-sessions",
      version: 1,
      storage: createJSONStorage(() => localStorage),
      partialize: (state) => ({
        sessions: state.sessions,
        order: state.order,
      }),
      migrate: (persistedState) => {
        const state = (persistedState ?? {}) as {
          sessions?: Record<string, LegacyChatSession>;
          order?: string[];
        };
        const sessions: Record<string, ChatSession> = {};
        for (const [id, legacy] of Object.entries(state.sessions ?? {})) {
          const { repository, ...meta } = legacy;
          if (repository) {
            void putRepository(id, repository);
          }
          sessions[id] = meta;
        }
        return { sessions, order: state.order ?? [] };
      },
      onRehydrateStorage: () => (state) => {
        state?.setHydrated();
      },
    },
  ),
);
