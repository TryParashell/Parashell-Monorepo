"use client";

import * as React from "react";
import {
  ArrowDownIcon,
  CheckIcon,
  ChevronLeftIcon,
  ChevronRightIcon,
  CopyIcon,
  LoaderIcon,
  RefreshCwIcon,
  SquareIcon,
} from "lucide-react";
import {
  ActionBarPrimitive,
  AuiIf,
  BranchPickerPrimitive,
  ComposerPrimitive,
  ErrorPrimitive,
  MessagePrimitive,
  ThreadPrimitive,
  useAuiState,
  useMessage,
  useThreadRuntime,
  type PartState,
} from "@assistant-ui/react";
import "@assistant-ui/react-markdown/styles/dot.css";
import { Button } from "@/components/ui/button";
import { TooltipIconButton } from "@/components/assistant-ui/tooltip-icon-button";
import { MarkdownText } from "@/components/assistant-ui/markdown-text";
import { ToolFallback } from "@/components/assistant-ui/tool-fallback";
import { SetChatNameToolCall } from "@/components/assistant-ui/set-chat-name-tool";
import { SET_CHAT_NAME_TOOL } from "@/lib/chat-title-tool";
import { ToolCallGroup } from "@/components/assistant-ui/tool-group";
import { ToolCallsGroup } from "@/components/assistant-ui/tool-calls-group";
import { Reasoning } from "@/components/assistant-ui/reasoning";
import { ReasoningGroupByIndices } from "@/components/assistant-ui/reasoning-group";
import {
  ComposerAddAttachment,
  ComposerAttachments,
  UserMessageAttachments,
} from "@/components/assistant-ui/attachment";
import { ModelSelector } from "@/components/assistant-ui/model-selector";
import { useModelStore } from "@/lib/model-store";
import { ContextGauge } from "@/components/assistant-ui/context-gauge";
import { MessageStats } from "@/components/assistant-ui/message-stats";
import { SettingsCommand } from "@/components/assistant-ui/settings-command";
import { ChatTitle } from "@/components/assistant-ui/chat-title";
import { ChatsCommand } from "@/components/assistant-ui/chats-command";
import { Separator } from "@/components/ui/separator";
import { DocumentMentionPopover } from "@/components/assistant-ui/document-mention-popover";
import { ErrorToastViewport } from "@/components/assistant-ui/error-toast";
import { UserMenu } from "@/components/auth/user-menu";
import {
  SubagentPanel,
  SubagentPanelToggle,
} from "@/components/subagents/subagent-panel";
import { Backlight } from "@/components/magicui/backlight";
import { ShineBorder } from "@/components/magicui/shine-border";
import {
  SUGGEST_FOLLOW_UPS_TOOL,
  parseFollowUpSuggestions,
} from "@/lib/follow-up-tool";
import { ArrowUpIcon, KeyReturnIcon } from "@phosphor-icons/react";
import { cn } from "@/lib/utils";
import Image from "next/image";

const TOOL_CALLS_GROUP_KEY = "group-tool-calls";
const TOOL_GROUP_PREFIX = "group-tool:";
const REASONING_GROUP_KEY = "group-reasoning";

const HIDDEN_TOOLS = new Set<string>([SUGGEST_FOLLOW_UPS_TOOL]);

function groupAssistantParts(
  part: PartState,
): readonly `group-${string}`[] | null {
  if (part.type === "reasoning") return [REASONING_GROUP_KEY];
  if (part.type === "tool-call") {
    if (HIDDEN_TOOLS.has(part.toolName)) return null;
    return [TOOL_CALLS_GROUP_KEY, `${TOOL_GROUP_PREFIX}${part.toolName}`];
  }
  return null;
}

function ThreadTopBar() {
  return (
    <div className="animate-in slide-in-from-top-2 fade-in absolute inset-x-0 top-0 z-30 duration-300 ease-out">
      <div className="@container flex h-9 items-center gap-2 border-b bg-background/55 px-3 backdrop-blur-xl backdrop-saturate-150 supports-[backdrop-filter]:bg-background/40">
        <ChatTitle />
        <div className="ml-auto flex shrink-0 items-center gap-2">
          <SubagentPanelToggle />
          <ChatsCommand />
          <Separator orientation="vertical" className="self-stretch" />
          <UserMenu />
        </div>
      </div>
    </div>
  );
}

export function Thread() {
  return (
    <ThreadPrimitive.Root
      className="relative flex h-full flex-col bg-background text-sm"
      style={
        {
          "--thread-max-width": "44rem",
          "--composer-radius": "20px",
          "--composer-padding": "8px",
        } as React.CSSProperties
      }
    >
      <ThreadTopBar />
      <SubagentPanel />
      <ThreadPrimitive.Viewport
        turnAnchor="top"
        autoScroll
        className={cn(
          "relative flex flex-1 flex-col overflow-x-hidden overflow-y-auto scroll-smooth px-4 pt-4 transition-[padding] duration-300",
          "pt-12",
        )}
      >
        <ThreadPrimitive.Empty>
          <div className="pointer-events-none absolute inset-0 flex items-center justify-center">
            <Image
              src="/logo.svg"
              alt=""
              aria-hidden
              width={500}
              height={500}
              priority
              className="h-auto w-[min(55%,360px)] opacity-20 select-none"
            />
          </div>
        </ThreadPrimitive.Empty>

        <div className="mx-auto flex w-full max-w-[var(--thread-max-width)] flex-1 flex-col">
          <ThreadPrimitive.Messages
            components={{
              UserMessage,
              EditComposer,
              AssistantMessage,
            }}
          />
        </div>

        <ThreadPrimitive.ViewportFooter className="sticky bottom-0 mx-auto mt-auto flex w-full max-w-[var(--thread-max-width)] flex-col gap-3 overflow-visible rounded-t-3xl bg-background pb-4">
          <ThreadScrollToBottom />
          <Composer />
        </ThreadPrimitive.ViewportFooter>
      </ThreadPrimitive.Viewport>
    </ThreadPrimitive.Root>
  );
}

function ComposerShineBorder() {
  const isRunning = useAuiState((s) => s.thread.isRunning);
  return (
    <ShineBorder
      borderWidth={2}
      duration={8}
      shineColor={["#BF364C", "#6647B4"]}
      className={cn(
        "z-10 rounded-2xl transition-opacity duration-700 ease-out",
        isRunning ? "opacity-100" : "opacity-0",
      )}
    />
  );
}

function Composer() {
  const hasMessages = useAuiState((s) => s.thread.messages.length > 0);
  const isRunning = useAuiState((s) => s.thread.isRunning);
  const hasModel = useModelStore((s) => s.selectedModel !== null);
  const placeholder = hasMessages
    ? "Ask a question, or give Parashell a task"
    : "Ask Parashell to add features, run a simulation or get creative";

  const blockSendWithoutModel = React.useCallback(
    (event: React.KeyboardEvent<HTMLTextAreaElement>) => {
      if (event.key === "Enter" && !event.shiftKey && !hasModel) {
        event.preventDefault();
        event.stopPropagation();
      }
    },
    [hasModel],
  );

  return (
    <ComposerPrimitive.Unstable_TriggerPopoverRoot>
      <div className="relative flex w-full flex-col">
        <ErrorToastViewport />
        <DocumentMentionPopover />
        <ComposerPrimitive.Root className="relative z-10 flex w-full flex-col">
          <ComposerPrimitive.AttachmentDropzone
            className={cn(
              "relative flex w-full flex-col rounded-2xl border border-input bg-background px-1 pt-2 outline-none transition-shadow data-[dragging=true]:border-dashed data-[dragging=true]:border-ring data-[dragging=true]:bg-accent/50",
              !isRunning &&
                "has-[textarea:focus-visible]:border-ring has-[textarea:focus-visible]:ring-2 has-[textarea:focus-visible]:ring-ring/20",
            )}
          >
            <ComposerShineBorder />
            <ContextGauge className="absolute top-3 right-3 z-10" />
            <ComposerAttachments />
            <ComposerPrimitive.Input
              placeholder={placeholder}
              className="mb-1 max-h-32 min-h-14 w-full resize-none bg-transparent pt-2 pr-10 pb-3 pl-3 text-sm outline-none placeholder:text-muted-foreground focus-visible:ring-0"
              rows={1}
              autoFocus
              aria-label="Message input"
              onKeyDownCapture={blockSendWithoutModel}
            />
            <ComposerAction />
          </ComposerPrimitive.AttachmentDropzone>
        </ComposerPrimitive.Root>
      </div>
    </ComposerPrimitive.Unstable_TriggerPopoverRoot>
  );
}

function ComposerAction() {
  const composerCanSend = useAuiState((s) => s.composer.canSend);
  const hasModel = useModelStore((s) => s.selectedModel !== null);
  const canSend = composerCanSend && hasModel;
  return (
    <div className="relative mx-2 mb-2 flex items-center justify-between gap-2">
      <div className="flex items-center gap-1.5">
        <ComposerAddAttachment />
        <SettingsCommand />
        <ModelSelector />
      </div>
      <div className="flex items-center gap-2.5">
        <AuiIf condition={(s) => !s.thread.isRunning}>
          <Backlight blur={8} saturate={2.2} active={canSend}>
            <ComposerPrimitive.Send asChild>
              <TooltipIconButton
                tooltip={hasModel ? "Send message" : "Select a model to send"}
                side="bottom"
                variant="default"
                size="icon"
                className="size-8 rounded-full bg-primary text-primary-foreground hover:bg-primary/90"
                aria-label="Send message"
                disabled={!hasModel}
              >
                <KeyReturnIcon className="size-4" weight="bold" />
              </TooltipIconButton>
            </ComposerPrimitive.Send>
          </Backlight>
        </AuiIf>
        <AuiIf condition={(s) => s.thread.isRunning}>
          <ComposerPrimitive.Cancel asChild>
            <Button
              type="button"
              variant="default"
              size="icon"
              className="size-8 rounded-full"
              aria-label="Stop generating"
            >
              <SquareIcon className="size-3 fill-current" />
            </Button>
          </ComposerPrimitive.Cancel>
        </AuiIf>
      </div>
    </div>
  );
}

function ThreadScrollToBottom() {
  return (
    <ThreadPrimitive.ScrollToBottom asChild>
      <TooltipIconButton
        tooltip="Scroll to bottom"
        variant="outline"
        className="absolute -top-12 z-10 size-9 self-center rounded-full p-4 disabled:invisible"
      >
        <ArrowDownIcon />
      </TooltipIconButton>
    </ThreadPrimitive.ScrollToBottom>
  );
}

function UserMessage() {
  return (
    <MessagePrimitive.Root
      className="fade-in slide-in-from-bottom-1 animate-in mx-auto flex w-full max-w-[calc(var(--thread-max-width)+2rem)] flex-col gap-2 px-2 py-3 duration-150"
      data-role="user"
    >
      <UserMessageAttachments />
      <ActionBarPrimitive.Edit asChild>
        <button
          type="button"
          aria-label="Edit message"
          className="w-full cursor-pointer rounded-lg border border-border/40 bg-muted/40 px-4 py-1 text-left break-words whitespace-pre-wrap text-foreground transition-colors hover:border-ring/50 hover:bg-muted focus-visible:border-ring focus-visible:ring-2 focus-visible:ring-ring/20 focus-visible:outline-none"
        >
          <MessagePrimitive.Parts />
        </button>
      </ActionBarPrimitive.Edit>
      <BranchPicker className="-mr-1 justify-end" />
    </MessagePrimitive.Root>
  );
}

const EDIT_DISMISS_IGNORE_SELECTOR =
  "[data-radix-popper-content-wrapper],[data-slot=select-content],[data-reasoning-effort-popover],[role=dialog],[role=listbox],[role=menu]";

function EditComposer() {
  const wrapperRef = React.useRef<HTMLDivElement>(null);
  const cancelRef = React.useRef<HTMLButtonElement>(null);

  React.useEffect(() => {
    const handlePointerDown = (event: PointerEvent) => {
      const wrapper = wrapperRef.current;
      if (!wrapper) return;
      const target = event.target;
      if (!(target instanceof Element)) return;
      if (wrapper.contains(target)) return;
      if (target.closest(EDIT_DISMISS_IGNORE_SELECTOR)) return;
      cancelRef.current?.click();
    };
    document.addEventListener("pointerdown", handlePointerDown, true);
    return () =>
      document.removeEventListener("pointerdown", handlePointerDown, true);
  }, []);

  return (
    <MessagePrimitive.Root className="mx-auto flex w-full max-w-[calc(var(--thread-max-width)+2rem)] flex-col px-2 py-3">
      <div ref={wrapperRef}>
        <ComposerPrimitive.Root className="relative flex w-full flex-col rounded-lg border border-border/40 bg-muted/40 px-1 pt-1">
          <ShineBorder
            borderWidth={2}
            duration={8}
            shineColor={["#BF364C", "#6647B4"]}
            className="z-10 rounded-[inherit]"
          />
          <ComposerAttachments />
          <ComposerPrimitive.Input
            className="max-h-40 min-h-9 w-full resize-none bg-transparent px-3 py-2 text-sm text-foreground outline-none"
            autoFocus
          />
          <div className="mx-1 mb-1 flex items-center justify-between gap-2">
            <div className="flex items-center gap-1.5">
              <ComposerAddAttachment />
              <ModelSelector />
            </div>
            <ComposerPrimitive.Send asChild>
              <TooltipIconButton
                tooltip="Update message"
                side="bottom"
                variant="default"
                size="icon"
                className="size-7 rounded-full bg-primary text-primary-foreground hover:bg-primary/90"
                aria-label="Update message"
              >
                <ArrowUpIcon className="size-3.5" weight="bold" />
              </TooltipIconButton>
            </ComposerPrimitive.Send>
          </div>
          <ComposerPrimitive.Cancel asChild>
            <button
              ref={cancelRef}
              type="button"
              tabIndex={-1}
              aria-hidden
              className="sr-only"
            />
          </ComposerPrimitive.Cancel>
        </ComposerPrimitive.Root>
      </div>
    </MessagePrimitive.Root>
  );
}

function AssistantMessage() {
  return (
    <MessagePrimitive.Root
      className="fade-in slide-in-from-bottom-1 animate-in relative mx-auto w-full max-w-[var(--thread-max-width)] py-3 duration-150"
      data-role="assistant"
    >
      <div className="break-words px-2 leading-relaxed text-foreground">
        <MessagePrimitive.GroupedParts groupBy={groupAssistantParts}>
          {({ part, children }) => {
            if ("indices" in part) {
              if (part.type === TOOL_CALLS_GROUP_KEY) {
                return (
                  <ToolCallsGroup indices={part.indices}>
                    {children}
                  </ToolCallsGroup>
                );
              }
              if (part.type.startsWith(TOOL_GROUP_PREFIX)) {
                const toolName = part.type.slice(TOOL_GROUP_PREFIX.length);
                return (
                  <ToolCallGroup toolName={toolName} indices={part.indices}>
                    {children}
                  </ToolCallGroup>
                );
              }
              if (part.type === REASONING_GROUP_KEY) {
                return (
                  <ReasoningGroupByIndices indices={part.indices}>
                    {children}
                  </ReasoningGroupByIndices>
                );
              }
              return <>{children}</>;
            }

            switch (part.type) {
              case "text":
                return <MarkdownText />;
              case "reasoning":
                return <Reasoning {...part} />;
              case "tool-call":
                if (HIDDEN_TOOLS.has(part.toolName)) return null;
                if (part.toolName === SET_CHAT_NAME_TOOL)
                  return <SetChatNameToolCall {...part} />;
                return <ToolFallback {...part} />;
              default:
                return null;
            }
          }}
        </MessagePrimitive.GroupedParts>
        <MessageError />
        <AuiIf
          condition={(s) =>
            s.thread.isRunning && s.message.content.length === 0
          }
        >
          <div className="flex items-center gap-2 text-muted-foreground">
            <LoaderIcon className="size-4 animate-spin" />
            <span className="text-sm">Waiting for network...</span>
          </div>
        </AuiIf>
      </div>
      <div className="mt-1 ml-2 flex min-h-6 items-center">
        <BranchPicker />
        <AssistantActionBar />
      </div>
      <FollowUpSuggestions />
    </MessagePrimitive.Root>
  );
}

function selectFollowUps(state: { content: readonly unknown[] }): string {
  for (let i = state.content.length - 1; i >= 0; i -= 1) {
    const part = state.content[i] as {
      type?: string;
      toolName?: string;
      args?: { suggestions?: unknown };
    };
    if (
      part?.type === "tool-call" &&
      part.toolName === SUGGEST_FOLLOW_UPS_TOOL
    ) {
      return parseFollowUpSuggestions(part.args?.suggestions).join("\n");
    }
  }
  return "";
}

function FollowUpSuggestions() {
  const isLast = useMessage((m) => m.isLast);
  const isRunning = useAuiState((s) => s.thread.isRunning);
  const serialized = useMessage(selectFollowUps);
  const threadRuntime = useThreadRuntime();

  if (!isLast || isRunning || serialized.length === 0) return null;

  const suggestions = serialized.split("\n");

  const sendSuggestion = (prompt: string) => {
    if (threadRuntime.getState().isRunning) return;
    threadRuntime.append({
      role: "user",
      content: [{ type: "text", text: prompt }],
      runConfig: threadRuntime.composer.getState().runConfig,
    });
  };

  return (
    <nav
      aria-label="Suggested follow-up questions"
      className="animate-in fade-in slide-in-from-bottom-1 mt-4 ml-2 flex flex-wrap gap-2 duration-200"
    >
      {suggestions.map((prompt) => (
        <button
          key={prompt}
          type="button"
          onClick={() => sendSuggestion(prompt)}
          className="cursor-pointer rounded-full border bg-background px-3 py-1 text-sm text-foreground transition-colors hover:bg-muted focus-visible:border-ring focus-visible:ring-2 focus-visible:ring-ring/20 focus-visible:outline-none"
        >
          {prompt}
        </button>
      ))}
    </nav>
  );
}

function MessageError() {
  return (
    <MessagePrimitive.Error>
      <ErrorPrimitive.Root className="mt-2 rounded-md border border-destructive bg-destructive/10 p-3 text-sm text-destructive dark:bg-destructive/5 dark:text-red-200">
        <ErrorPrimitive.Message className="line-clamp-2" />
      </ErrorPrimitive.Root>
    </MessagePrimitive.Error>
  );
}

function AssistantActionBar() {
  return (
    <ActionBarPrimitive.Root
      hideWhenRunning
      autohide="not-last"
      className="-ml-1 flex gap-1 text-muted-foreground"
    >
      <ActionBarPrimitive.Copy asChild>
        <TooltipIconButton tooltip="Copy">
          <AuiIf condition={(s) => s.message.isCopied}>
            <CheckIcon />
          </AuiIf>
          <AuiIf condition={(s) => !s.message.isCopied}>
            <CopyIcon />
          </AuiIf>
        </TooltipIconButton>
      </ActionBarPrimitive.Copy>
      <ActionBarPrimitive.Reload asChild>
        <TooltipIconButton tooltip="Regenerate">
          <RefreshCwIcon />
        </TooltipIconButton>
      </ActionBarPrimitive.Reload>
      <MessageStats />
    </ActionBarPrimitive.Root>
  );
}

function BranchPicker({
  className,
  ...rest
}: BranchPickerPrimitive.Root.Props) {
  return (
    <BranchPickerPrimitive.Root
      hideWhenSingleBranch
      className={cn(
        "mr-2 -ml-2 inline-flex items-center text-xs text-muted-foreground",
        className,
      )}
      {...rest}
    >
      <BranchPickerPrimitive.Previous asChild>
        <TooltipIconButton tooltip="Previous">
          <ChevronLeftIcon />
        </TooltipIconButton>
      </BranchPickerPrimitive.Previous>
      <span className="font-medium">
        <BranchPickerPrimitive.Number /> / <BranchPickerPrimitive.Count />
      </span>
      <BranchPickerPrimitive.Next asChild>
        <TooltipIconButton tooltip="Next">
          <ChevronRightIcon />
        </TooltipIconButton>
      </BranchPickerPrimitive.Next>
    </BranchPickerPrimitive.Root>
  );
}
