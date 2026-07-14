"use client";

import * as React from "react";

import { useChatSessionStore } from "@/lib/chat-session-store";
import { useAuthStore } from "@/lib/auth/auth-store";
import { useSubagentStore, subagentIsActive } from "@/lib/subagents/store";
import { SubagentRunner } from "@/components/subagents/subagent-runner";

export function SubagentManager() {
  const activeChatId = useChatSessionStore((s) => s.activeId);
  const authStatus = useAuthStore((s) => s.status);
  const hydratedChatId = useSubagentStore((s) => s.hydratedChatId);
  const subagents = useSubagentStore((s) => s.subagents);
  const order = useSubagentStore((s) => s.order);

  React.useEffect(() => {
    if (authStatus !== "authenticated") return;
    if (!activeChatId) return;
    if (hydratedChatId === activeChatId) return;
    void useSubagentStore.getState().hydrate(activeChatId);
  }, [authStatus, activeChatId, hydratedChatId]);

  const activeRunnerIds = React.useMemo(() => {
    if (!activeChatId) return [];
    return order.filter((id) => {
      const view = subagents[id];
      return (
        view !== undefined &&
        view.chatId === activeChatId &&
        subagentIsActive(view)
      );
    });
  }, [order, subagents, activeChatId]);

  return (
    <>
      {activeRunnerIds.map((id) => (
        <SubagentRunner key={id} subagentId={id} />
      ))}
    </>
  );
}
