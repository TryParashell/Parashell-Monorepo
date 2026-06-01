import { create } from "zustand"

export type ChatTitleData = {
  name: string
  icon: string
}

type ChatTitleStore = {
  name: string | null
  icon: string | null
  setTitle: (title: ChatTitleData) => void
  setName: (name: string) => void
  reset: () => void
}

export const useChatTitleStore = create<ChatTitleStore>((set) => ({
  name: null,
  icon: null,
  setTitle: (title) => set({ name: title.name, icon: title.icon }),
  setName: (name) => set({ name }),
  reset: () => set({ name: null, icon: null }),
}))
