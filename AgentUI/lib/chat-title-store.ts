import { create } from "zustand"

export type ChatTitleData = {
  name: string
  icon: string
}

type ChatTitleStore = {
  name: string | null
  icon: string | null
  starred: boolean
  setTitle: (title: ChatTitleData) => void
  setName: (name: string) => void
  toggleStarred: () => void
  reset: () => void
}

export const useChatTitleStore = create<ChatTitleStore>((set) => ({
  name: null,
  icon: null,
  starred: false,
  setTitle: (title) => set({ name: title.name, icon: title.icon }),
  setName: (name) => set({ name }),
  toggleStarred: () => set((state) => ({ starred: !state.starred })),
  reset: () => set({ name: null, icon: null, starred: false }),
}))
