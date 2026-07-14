import { create } from "zustand";

type SubagentPanelStore = {
  open: boolean;
  toggle: () => void;
  close: () => void;
  show: () => void;
};

export const useSubagentPanelStore = create<SubagentPanelStore>((set) => ({
  open: false,
  toggle: () => set((state) => ({ open: !state.open })),
  close: () => set({ open: false }),
  show: () => set({ open: true }),
}));
