"use client";

import * as React from "react";
import {
  CaretDownIcon,
  PaperPlaneRightIcon,
  StopCircleIcon,
} from "@phosphor-icons/react";

import { Button } from "@/components/ui/button";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Textarea } from "@/components/ui/textarea";
import { Separator } from "@/components/ui/separator";
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@/components/ui/collapsible";
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from "@/components/ui/popover";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from "@/components/ui/alert-dialog";
import { TooltipIconButton } from "@/components/assistant-ui/tooltip-icon-button";
import { cn } from "@/lib/utils";
import { SubagentStatusBadge } from "@/components/subagents/subagent-status-badge";
import { SubagentThoughts } from "@/components/subagents/subagent-thoughts";
import { useSubagentStore, subagentIsActive } from "@/lib/subagents/store";
import type { SubagentView } from "@/lib/subagents/store";

export function SubagentCard({ subagentId }: { subagentId: string }) {
  const subagent = useSubagentStore((s) => s.subagents[subagentId]);
  const [open, setOpen] = React.useState(true);

  if (!subagent) return null;

  return (
    <Collapsible
      open={open}
      onOpenChange={setOpen}
      className="rounded-lg border border-border bg-card"
    >
      <div className="flex items-start gap-2 p-3">
        <CollapsibleTrigger asChild>
          <button
            type="button"
            className="mt-0.5 flex min-w-0 flex-1 items-start gap-2 text-left"
            aria-label={open ? "Collapse subagent" : "Expand subagent"}
          >
            <CaretDownIcon
              size={14}
              weight="bold"
              className={cn(
                "mt-1 shrink-0 text-muted-foreground transition-transform",
                open ? "" : "-rotate-90",
              )}
            />
            <span className="flex min-w-0 flex-1 flex-col gap-1">
              <span className="truncate text-sm font-medium text-foreground">
                {subagent.label}
              </span>
              <span className="flex flex-wrap items-center gap-1.5">
                <SubagentStatusBadge status={subagent.status} />
                <span className="max-w-[12rem] truncate text-[0.625rem] text-muted-foreground">
                  {subagent.modelId}
                </span>
                {subagent.depth > 1 && (
                  <span className="text-[0.625rem] text-muted-foreground">
                    depth {subagent.depth}
                  </span>
                )}
              </span>
            </span>
          </button>
        </CollapsibleTrigger>
        <SubagentControls subagent={subagent} />
      </div>

      <CollapsibleContent>
        <Separator />
        <div className="p-3">
          {subagent.error && (
            <p className="mb-2 rounded-md border border-destructive/40 bg-destructive/10 p-2 text-xs text-destructive">
              {subagent.error}
            </p>
          )}
          <ScrollArea className="max-h-72 w-full">
            <div className="min-w-0">
              <SubagentThoughts transcript={subagent.transcript} />
            </div>
          </ScrollArea>
        </div>
      </CollapsibleContent>
    </Collapsible>
  );
}

function SubagentControls({ subagent }: { subagent: SubagentView }) {
  const active = subagentIsActive(subagent);
  const kill = useSubagentStore((s) => s.kill);
  const inject = useSubagentStore((s) => s.inject);
  const [injectOpen, setInjectOpen] = React.useState(false);
  const [injectText, setInjectText] = React.useState("");
  const [sending, setSending] = React.useState(false);

  const handleInject = React.useCallback(async () => {
    const content = injectText.trim();
    if (content.length === 0) return;
    setSending(true);
    try {
      await inject(subagent.id, content);
      setInjectText("");
      setInjectOpen(false);
    } finally {
      setSending(false);
    }
  }, [inject, injectText, subagent.id]);

  if (!active) return null;

  return (
    <div className="flex shrink-0 items-center gap-0.5">
      <Popover open={injectOpen} onOpenChange={setInjectOpen}>
        <PopoverTrigger asChild>
          <TooltipIconButton
            tooltip="Inject context"
            side="bottom"
            className="size-7"
          >
            <PaperPlaneRightIcon size={14} />
          </TooltipIconButton>
        </PopoverTrigger>
        <PopoverContent align="end" className="w-72 space-y-2">
          <p className="text-xs font-medium text-foreground">
            Steer this subagent
          </p>
          <Textarea
            value={injectText}
            onChange={(event) => setInjectText(event.target.value)}
            placeholder="Add context or a course correction…"
            className="min-h-20 text-xs"
            aria-label="Context to inject"
          />
          <div className="flex justify-end">
            <Button
              size="sm"
              className="h-7 text-xs"
              disabled={sending || injectText.trim().length === 0}
              onClick={handleInject}
            >
              Send
            </Button>
          </div>
        </PopoverContent>
      </Popover>

      <AlertDialog>
        <AlertDialogTrigger asChild>
          <TooltipIconButton
            tooltip="Stop subagent"
            side="bottom"
            className="size-7 text-muted-foreground hover:text-destructive"
          >
            <StopCircleIcon size={15} />
          </TooltipIconButton>
        </AlertDialogTrigger>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Stop this subagent?</AlertDialogTitle>
            <AlertDialogDescription>
              {subagent.label} and any subagents it spawned will be stopped
              immediately. Its transcript is kept.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>Cancel</AlertDialogCancel>
            <AlertDialogAction
              onClick={() => {
                void kill(subagent.id);
              }}
            >
              Stop
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </div>
  );
}
