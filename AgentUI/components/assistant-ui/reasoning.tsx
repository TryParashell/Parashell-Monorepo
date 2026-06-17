"use client";

import { memo, useCallback, useRef, useState } from "react";
import Image from "next/image";
import {
  useScrollLock,
  useAuiState,
  type ReasoningMessagePartComponent,
  type ReasoningGroupComponent,
} from "@assistant-ui/react";
import { MarkdownText } from "@/components/assistant-ui/markdown-text";
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@/components/ui/collapsible";
import { cn } from "@/lib/utils";

const ANIMATION_DURATION = 200;

export type ReasoningRootProps = Omit<
  React.ComponentProps<typeof Collapsible>,
  "open" | "onOpenChange"
> & {
  open?: boolean;
  onOpenChange?: (open: boolean) => void;
  defaultOpen?: boolean;
};

function ReasoningRoot({
  className,
  open: controlledOpen,
  onOpenChange: controlledOnOpenChange,
  defaultOpen = false,
  children,
  ...props
}: ReasoningRootProps) {
  const collapsibleRef = useRef<HTMLDivElement>(null);
  const [uncontrolledOpen, setUncontrolledOpen] = useState(defaultOpen);
  const lockScroll = useScrollLock(collapsibleRef, ANIMATION_DURATION);

  const isControlled = controlledOpen !== undefined;
  const isOpen = isControlled ? controlledOpen : uncontrolledOpen;

  const handleOpenChange = useCallback(
    (open: boolean) => {
      if (!open) {
        lockScroll();
      }
      if (!isControlled) {
        setUncontrolledOpen(open);
      }
      controlledOnOpenChange?.(open);
    },
    [lockScroll, isControlled, controlledOnOpenChange],
  );

  return (
    <Collapsible
      ref={collapsibleRef}
      data-slot="reasoning-root"
      open={isOpen}
      onOpenChange={handleOpenChange}
      className={cn("aui-reasoning-root mb-3 w-full", className)}
      style={
        {
          "--animation-duration": `${ANIMATION_DURATION}ms`,
        } as React.CSSProperties
      }
      {...props}
    >
      {children}
    </Collapsible>
  );
}

function ReasoningTrigger({
  active,
  duration,
  className,
  ...props
}: React.ComponentProps<typeof CollapsibleTrigger> & {
  active?: boolean;
  duration?: number;
}) {
  const doneLabel =
    duration != null
      ? duration >= 60
        ? `Thought for ${Math.round(duration / 60)}m`
        : `Thought for ${duration}s`
      : "Pondering...";

  return (
    <CollapsibleTrigger
      data-slot="reasoning-trigger"
      className={cn(
        "aui-reasoning-trigger flex items-center gap-1.5 py-0.5 opacity-50 transition-opacity hover:opacity-70 cursor-pointer",
        className,
      )}
      {...props}
    >
      <Image
        src="/brainiac.svg"
        alt=""
        aria-hidden
        width={14}
        height={14}
        data-slot="reasoning-trigger-icon"
        className="aui-reasoning-trigger-icon size-3.5 shrink-0"
      />
      {active ? (
        <span
          data-slot="reasoning-trigger-label"
          className="shimmer text-xs"
          style={
            {
              color: "#BF364C",
              "--shimmer-color": "#6647B4",
            } as React.CSSProperties
          }
        >
          Pondering...
        </span>
      ) : (
        <span
          data-slot="reasoning-trigger-label"
          className="text-xs text-foreground/40"
        >
          {doneLabel}
        </span>
      )}
    </CollapsibleTrigger>
  );
}

function ReasoningContent({
  className,
  children,
  ...props
}: React.ComponentProps<typeof CollapsibleContent>) {
  return (
    <CollapsibleContent
      data-slot="reasoning-content"
      className={cn(
        "aui-reasoning-content overflow-hidden",
        "data-[state=closed]:animate-none",
        "data-[state=open]:animate-none",
        className,
      )}
      {...props}
    >
      {children}
    </CollapsibleContent>
  );
}

function ReasoningText({ className, ...props }: React.ComponentProps<"div">) {
  return (
    <div
      data-slot="reasoning-text"
      className={cn(
        "aui-reasoning-text mt-1.5 max-h-48 overflow-y-auto ps-5 leading-relaxed",
        "text-xs text-foreground/35",
        className,
      )}
      {...props}
    />
  );
}

const ReasoningImpl: ReasoningMessagePartComponent = () => <MarkdownText />;

const ReasoningGroupImpl: ReasoningGroupComponent = ({
  children,
  startIndex,
  endIndex,
}) => {
  const isReasoningStreaming = useAuiState((s) => {
    if (s.message.status?.type !== "running") return false;
    const lastIndex = s.message.parts.length - 1;
    if (lastIndex < 0) return false;
    const lastType = s.message.parts[lastIndex]?.type;
    if (lastType !== "reasoning") return false;
    return lastIndex >= startIndex && lastIndex <= endIndex;
  });

  const startedAtRef = useRef<number | null>(null);
  const [durationSec, setDurationSec] = useState<number | undefined>(undefined);

  if (isReasoningStreaming && startedAtRef.current === null) {
    startedAtRef.current = Date.now();
  }

  const prevStreamingRef = useRef(isReasoningStreaming);
  if (
    prevStreamingRef.current &&
    !isReasoningStreaming &&
    startedAtRef.current !== null
  ) {
    const elapsed = Math.round((Date.now() - startedAtRef.current) / 1000);
    if (durationSec === undefined) {
      setDurationSec(elapsed);
    }
  }
  prevStreamingRef.current = isReasoningStreaming;

  return (
    <ReasoningRoot defaultOpen={false}>
      <ReasoningTrigger active={isReasoningStreaming} duration={durationSec} />
      <ReasoningContent aria-busy={isReasoningStreaming}>
        <ReasoningText>{children}</ReasoningText>
      </ReasoningContent>
    </ReasoningRoot>
  );
};

const Reasoning = memo(
  ReasoningImpl,
) as unknown as ReasoningMessagePartComponent & {
  Root: typeof ReasoningRoot;
  Trigger: typeof ReasoningTrigger;
  Content: typeof ReasoningContent;
  Text: typeof ReasoningText;
};

Reasoning.displayName = "Reasoning";
Reasoning.Root = ReasoningRoot;
Reasoning.Trigger = ReasoningTrigger;
Reasoning.Content = ReasoningContent;
Reasoning.Text = ReasoningText;

const ReasoningGroup = memo(ReasoningGroupImpl);
ReasoningGroup.displayName = "ReasoningGroup";

export {
  Reasoning,
  ReasoningGroup,
  ReasoningRoot,
  ReasoningTrigger,
  ReasoningContent,
  ReasoningText,
};
