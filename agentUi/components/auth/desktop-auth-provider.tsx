"use client";

import * as React from "react";

import { subscribeToDesktopAuth } from "@/lib/auth/desktop-bridge";
import { useAuthStore } from "@/lib/auth/auth-store";

const BRIDGE_TIMEOUT_MS = 4000;

export function DesktopAuthProvider({
  children,
}: {
  children: React.ReactNode;
}) {
  React.useEffect(() => {
    const setSession = useAuthStore.getState().setSession;
    const resolveUnauthenticated =
      useAuthStore.getState().resolveUnauthenticated;

    const unsubscribe = subscribeToDesktopAuth(setSession);
    const timer = window.setTimeout(resolveUnauthenticated, BRIDGE_TIMEOUT_MS);

    return () => {
      window.clearTimeout(timer);
      unsubscribe();
    };
  }, []);

  return <>{children}</>;
}
