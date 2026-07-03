"use client";

import * as React from "react";

import { useAuthStore } from "@/lib/auth/auth-store";
import { Spinner } from "@/components/ui/spinner";
import { SignedOutView } from "@/components/auth/signed-out-view";

export function AuthGate({ children }: { children: React.ReactNode }) {
  const status = useAuthStore((state) => state.status);

  if (status === "pending") {
    return (
      <div className="flex h-svh items-center justify-center bg-background">
        <Spinner className="size-6 text-muted-foreground" />
      </div>
    );
  }

  if (status === "unauthenticated") {
    return <SignedOutView />;
  }

  return <>{children}</>;
}
