"use client";

import { WrenchIcon } from "@phosphor-icons/react";

import { cn } from "@/lib/utils";
import type {
  SubagentThoughtPart,
  SubagentTranscriptEntry,
} from "@/lib/subagents/store";

function RoleLabel({ role }: { role: SubagentTranscriptEntry["role"] }) {
  const label =
    role === "assistant" ? "Subagent" : role === "user" ? "Task" : "System";
  return (
    <span className="text-[0.625rem] font-medium tracking-wide text-muted-foreground uppercase">
      {label}
    </span>
  );
}

function isVisiblePart(part: SubagentThoughtPart): boolean {
  if (part.kind === "reasoning") return false;
  if (part.kind === "text") return part.text.trim().length > 0;
  return true;
}

export function SubagentThoughts({
  transcript,
  className,
}: {
  transcript: SubagentTranscriptEntry[];
  className?: string;
}) {
  const entries = transcript.reduce<
    { role: SubagentTranscriptEntry["role"]; parts: SubagentThoughtPart[] }[]
  >((acc, entry) => {
    const parts = entry.parts.filter(isVisiblePart);
    if (parts.length > 0) acc.push({ role: entry.role, parts });
    return acc;
  }, []);

  if (entries.length === 0) {
    return (
      <p className={cn("text-xs text-muted-foreground", className)}>
        No activity yet.
      </p>
    );
  }

  return (
    <div className={cn("flex w-full min-w-0 flex-col gap-3", className)}>
      {entries.map((entry, entryIndex) => (
        <div
          key={entryIndex}
          className="flex min-w-0 flex-col gap-1.5 border-l-2 border-border pl-3"
        >
          <RoleLabel role={entry.role} />
          {entry.parts.map((part, partIndex) => {
            if (part.kind === "tool") {
              return (
                <div
                  key={partIndex}
                  className="flex min-w-0 items-center gap-1.5 text-xs text-foreground/70"
                >
                  <WrenchIcon size={13} className="shrink-0" weight="duotone" />
                  <span className="truncate font-medium">{part.toolName}</span>
                  {part.tooltip && (
                    <span className="truncate text-muted-foreground">
                      — {part.tooltip}
                    </span>
                  )}
                </div>
              );
            }
            return (
              <p
                key={partIndex}
                className="line-clamp-3 min-w-0 text-xs leading-relaxed break-words text-foreground"
              >
                {part.text}
              </p>
            );
          })}
        </div>
      ))}
    </div>
  );
}
