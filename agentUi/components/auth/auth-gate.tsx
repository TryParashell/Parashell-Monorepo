"use client";

import * as React from "react";

import { LoaderIcon } from "lucide-react";

import { useAuthStore } from "@/lib/auth/auth-store";
import { SignedOutView } from "@/components/auth/signed-out-view";

export function AuthGate({ children }: { children: React.ReactNode }) {
  const status = useAuthStore((state) => state.status);

  if (status === "pending") {
    return (
      <div className="flex h-svh items-center justify-center bg-background">
        <LoaderIcon className="size-6 animate-spin text-muted-foreground" />
      </div>
    );
  }

  if (status === "unauthenticated") {
    return <SignedOutView />;
  }

  return <>{children}</>;
}
