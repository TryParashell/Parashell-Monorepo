import { create } from "zustand";

import type { ParashellSession } from "@/lib/auth/session";

export type AuthStatus = "pending" | "authenticated" | "unauthenticated";

type AuthStore = {
  status: AuthStatus;
  session: ParashellSession | null;
  setSession: (session: ParashellSession | null) => void;
  resolveUnauthenticated: () => void;
  getAccessToken: () => string | null;
};

export const useAuthStore = create<AuthStore>((set, get) => ({
  status: "pending",
  session: null,

  setSession: (session) => {
    set({
      session,
      status: session ? "authenticated" : "unauthenticated",
    });
  },

  resolveUnauthenticated: () => {
    if (get().status === "pending") {
      set({ status: "unauthenticated", session: null });
    }
  },

  getAccessToken: () => get().session?.accessToken ?? null,
}));
