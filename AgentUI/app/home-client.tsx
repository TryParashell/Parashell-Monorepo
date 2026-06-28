"use client";

import { TooltipProvider } from "@/components/ui/tooltip";
import { RuntimeProvider } from "@/components/assistant-ui/runtime-provider";
import { Thread } from "@/components/assistant-ui/thread";
import { ClientGate } from "@/components/client-gate";
import { DesktopAuthProvider } from "@/components/auth/desktop-auth-provider";
import { AuthGate } from "@/components/auth/auth-gate";

export function HomeClient() {
  return (
    <ClientGate>
      <DesktopAuthProvider>
        <AuthGate>
          <RuntimeProvider>
            <TooltipProvider delayDuration={0}>
              <div className="h-svh overflow-hidden bg-background">
                <Thread />
              </div>
            </TooltipProvider>
          </RuntimeProvider>
        </AuthGate>
      </DesktopAuthProvider>
    </ClientGate>
  );
}
