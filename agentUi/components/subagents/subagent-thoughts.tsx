"use client";

import { BrainIcon, WrenchIcon } from "@phosphor-icons/react";

import { cn } from "@/lib/utils";
import type { SubagentTranscriptEntry } from "@/lib/subagents/store";

function RoleLabel({ role }: { role: SubagentTranscriptEntry["role"] }) {
  const label =
    role === "assistant" ? "Subagent" : role === "user" ? "Task" : "System";
  return (
    <span className="text-[0.625rem] font-medium tracking-wide text-muted-foreground uppercase">
      {label}
    </span>
  );
}

export function SubagentThoughts({
  transcript,
  className,
}: {
  transcript: SubagentTranscriptEntry[];
  className?: string;
}) {
  if (transcript.length === 0) {
    return (
      <p className={cn("text-xs text-muted-foreground", className)}>
        No activity yet.
      </p>
    );
  }

  return (
    <div className={cn("flex flex-col gap-3", className)}>
      {transcript.map((entry, entryIndex) => (
        <div
          key={entryIndex}
          className="flex flex-col gap-1.5 border-l-2 border-border pl-3"
        >
          <RoleLabel role={entry.role} />
          {entry.parts.map((part, partIndex) => {
            if (part.kind === "reasoning") {
              return (
                <div
                  key={partIndex}
                  className="flex items-start gap-1.5 text-xs text-muted-foreground italic"
                >
                  <BrainIcon
                    size={13}
                    className="mt-0.5 shrink-0"
                    weight="duotone"
                  />
                  <span className="whitespace-pre-wrap">{part.text}</span>
                </div>
              );
            }
            if (part.kind === "tool") {
              return (
                <div
                  key={partIndex}
                  className="flex items-center gap-1.5 text-xs text-foreground/70"
                >
                  <WrenchIcon size={13} className="shrink-0" weight="duotone" />
                  <span className="font-medium">{part.toolName}</span>
                  {part.tooltip && (
                    <span className="text-muted-foreground">
                      — {part.tooltip}
                    </span>
                  )}
                </div>
              );
            }
            return (
              <p
                key={partIndex}
                className="text-xs leading-relaxed whitespace-pre-wrap text-foreground"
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
