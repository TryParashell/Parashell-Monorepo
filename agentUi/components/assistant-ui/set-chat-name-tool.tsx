"use client";

import { memo, useMemo } from "react";
import { type ToolCallMessagePartComponent } from "@assistant-ui/react";
import type { Icon } from "@phosphor-icons/react";
import { ChatIcon } from "@phosphor-icons/react";

import { resolvePhosphorIcon } from "@/lib/phosphor-icon";

const DEFAULT_NAME = "New chat";

const SetChatNameToolCallImpl: ToolCallMessagePartComponent = ({ args }) => {
  const record = (args ?? {}) as { name?: unknown; icon?: unknown };

  const name = useMemo(() => {
    const value = typeof record.name === "string" ? record.name.trim() : "";
    return value.length > 0 ? value : DEFAULT_NAME;
  }, [record.name]);

  const Resolved: Icon = useMemo(() => {
    const value = typeof record.icon === "string" ? record.icon.trim() : "";
    return (value.length > 0 ? resolvePhosphorIcon(value) : null) ?? ChatIcon;
  }, [record.icon]);

  const label = `Named chat \u201c${name}\u201d`;

  return (
    <div
      data-slot="set-chat-name-tool-root"
      className="flex w-fit items-center gap-1.5 py-0.5"
    >
      <Resolved
        weight="duotone"
        aria-hidden
        className="size-3.5 shrink-0 text-foreground/40"
      />
      <span className="text-xs text-foreground/40">{label}</span>
    </div>
  );
};

const SetChatNameToolCall = memo(SetChatNameToolCallImpl);

SetChatNameToolCall.displayName = "SetChatNameToolCall";

export { SetChatNameToolCall };
