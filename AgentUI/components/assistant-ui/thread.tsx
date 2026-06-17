"use client";

import * as React from "react";

import {
  ArrowDownIcon,
  CheckIcon,
  ChevronLeftIcon,
  ChevronRightIcon,
  CopyIcon,
  LoaderIcon,
  PencilIcon,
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
} from "@assistant-ui/react";
import "@assistant-ui/react-markdown/styles/dot.css";
import { Button } from "@/components/ui/button";
import { TooltipIconButton } from "@/components/assistant-ui/tooltip-icon-button";
import { MarkdownText } from "@/components/assistant-ui/markdown-text";
import { ToolFallback } from "@/components/assistant-ui/tool-fallback";
import { Reasoning, ReasoningGroup } from "@/components/assistant-ui/reasoning";
import {
  ComposerAddAttachment,
  ComposerAttachments,
  UserMessageAttachments,
} from "@/components/assistant-ui/attachment";
import { ModelSelector } from "@/components/assistant-ui/model-selector";
import { ContextGauge } from "@/components/assistant-ui/context-gauge";
import { MessageStats } from "@/components/assistant-ui/message-stats";
import { SettingsCommand } from "@/components/assistant-ui/settings-command";
import { LegalNotice } from "@/components/assistant-ui/legal-notice";
import { ChatTitle } from "@/components/assistant-ui/chat-title";
import { ChatsCommand } from "@/components/assistant-ui/chats-command";
import { SET_CHAT_NAME_TOOL } from "@/lib/chat-title-tool";
import { useChatSessionStore } from "@/lib/chat-session-store";
import { KeyReturnIcon } from "@phosphor-icons/react";
import { cn } from "@/lib/utils";
import Image from "next/image";

const HiddenTool = () => null;

function ThreadTopBar() {
  return (
    <div className="animate-in slide-in-from-top-4 fade-in pointer-events-none absolute inset-x-2 top-2 z-30 duration-300 ease-out">
      <div className="@container pointer-events-auto flex h-11 items-center gap-2 rounded-2xl border bg-background/55 px-3 shadow-lg backdrop-blur-xl backdrop-saturate-150 supports-[backdrop-filter]:bg-background/40">
        <ChatTitle />
        <div className="ml-auto flex shrink-0 items-center">
          <ChatsCommand />
        </div>
      </div>
    </div>
  );
}

function NewChatBackdrop() {
  const hasMessages = useAuiState((s) => s.thread.messages.length > 0);
  const [mounted, setMounted] = React.useState(!hasMessages);
  const [active, setActive] = React.useState(false);

  React.useEffect(() => {
    if (!hasMessages) {
      setMounted(true);
      const frame = requestAnimationFrame(() => setActive(true));
      return () => cancelAnimationFrame(frame);
    }
    setActive(false);
    const timer = setTimeout(() => setMounted(false), 520);
    return () => clearTimeout(timer);
  }, [hasMessages]);

  if (!mounted) return null;

  return (
    <div
      aria-hidden
      className={cn(
        "pointer-events-none absolute inset-x-0 bottom-0 top-[calc(75%+90px)] -z-10 overflow-hidden",
        "transition-[transform,opacity] ease-out will-change-transform",
        hasMessages ? "duration-500" : "duration-700",
        active ? "translate-y-0 opacity-100" : "translate-y-full opacity-0",
      )}
    >
      <img
        src="/ui-assets/bg/Animation.svg"
        alt=""
        className="h-full w-full object-cover object-bottom select-none"
      />
    </div>
  );
}

export function Thread() {
  const hasTitle = useChatSessionStore((s) => s.activeId !== null);

  return (
    <ThreadPrimitive.Root
      className="relative isolate flex h-full flex-col bg-background text-sm"
      style={
        {
          "--thread-max-width": "44rem",
          "--composer-radius": "20px",
          "--composer-padding": "8px",
        } as React.CSSProperties
      }
    >
      <NewChatBackdrop />
      <ThreadTopBar />
      <ThreadPrimitive.Viewport
        turnAnchor="top"
        className={cn(
          "relative flex flex-1 flex-col overflow-x-hidden overflow-y-auto scroll-smooth px-4 pt-4 transition-[padding] duration-300",
          "pt-16",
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

        <div
          className={cn(
            "mx-auto flex w-full max-w-[var(--thread-max-width)] flex-1 flex-col transition-opacity duration-300",
            hasTitle ? "opacity-100" : "pointer-events-none opacity-0",
          )}
          aria-hidden={!hasTitle}
        >
          <ThreadPrimitive.Messages
            components={{
              UserMessage,
              EditComposer,
              AssistantMessage,
            }}
          />
        </div>

        {!hasTitle && (
          <AuiIf condition={(s) => s.thread.isRunning}>
            <div className="mx-auto flex w-full max-w-[var(--thread-max-width)] items-center gap-2 px-2 py-3 text-muted-foreground">
              <LoaderIcon className="size-4 animate-spin" />
              <span className="text-sm">Waiting for network...</span>
            </div>
          </AuiIf>
        )}

        <ThreadPrimitive.ViewportFooter className="sticky bottom-0 mx-auto mt-auto flex w-full max-w-[var(--thread-max-width)] flex-col gap-3 overflow-visible rounded-t-3xl bg-background pb-4">
          <ThreadScrollToBottom />
          <Composer />
          <LegalNotice />
        </ThreadPrimitive.ViewportFooter>
      </ThreadPrimitive.Viewport>
    </ThreadPrimitive.Root>
  );
}

function Composer() {
  const hasMessages = useAuiState((s) => s.thread.messages.length > 0);
  const placeholder = hasMessages
    ? "Ask a question, or give Parashell a task"
    : "Ask Parashell to add features, run a simulation or get creative";

  return (
    <ComposerPrimitive.Root className="relative flex w-full flex-col">
      <ComposerPrimitive.AttachmentDropzone className="flex w-full flex-col rounded-2xl border border-input bg-card px-1 pt-2 outline-none transition-shadow has-[textarea:focus-visible]:border-ring has-[textarea:focus-visible]:ring-2 has-[textarea:focus-visible]:ring-ring/20 data-[dragging=true]:border-dashed data-[dragging=true]:border-ring data-[dragging=true]:bg-accent/50">
        <ContextGauge className="absolute top-3 right-3 z-10" />
        <ComposerAttachments />
        <ComposerPrimitive.Input
          placeholder={placeholder}
          className="mb-1 max-h-32 min-h-14 w-full resize-none bg-transparent pt-2 pr-10 pb-3 pl-3 text-sm outline-none placeholder:text-muted-foreground focus-visible:ring-0"
          rows={1}
          autoFocus
          aria-label="Message input"
        />
        <ComposerAction />
      </ComposerPrimitive.AttachmentDropzone>
    </ComposerPrimitive.Root>
  );
}

function ComposerAction() {
  return (
    <div className="relative mx-2 mb-2 flex items-center justify-between gap-2">
      <div className="flex items-center gap-1.5">
        <ComposerAddAttachment />
        <SettingsCommand />
        <ModelSelector />
      </div>
      <div className="flex items-center gap-2.5">
        <AuiIf condition={(s) => !s.thread.isRunning}>
          <ComposerPrimitive.Send asChild>
            <TooltipIconButton
              tooltip="Send message"
              side="bottom"
              variant="default"
              size="icon"
              className="size-8 rounded-full bg-primary text-primary-foreground hover:bg-primary/90"
              aria-label="Send message"
            >
              <KeyReturnIcon className="size-4" weight="bold" />
            </TooltipIconButton>
          </ComposerPrimitive.Send>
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
      className="fade-in slide-in-from-bottom-1 animate-in mx-auto grid w-full max-w-[var(--thread-max-width)] auto-rows-auto grid-cols-[minmax(72px,1fr)_auto] content-start gap-y-2 px-2 py-3 duration-150"
      data-role="user"
    >
      <UserMessageAttachments />
      <div className="relative col-start-2 min-w-0">
        <div className="rounded-2xl bg-muted px-4 py-2.5 break-words text-foreground">
          <MessagePrimitive.Parts />
        </div>
        <div className="absolute top-1/2 left-0 -translate-x-full -translate-y-1/2 pr-2">
          <UserActionBar />
        </div>
      </div>
      <BranchPicker className="col-span-full col-start-1 row-start-3 -mr-1 justify-end" />
    </MessagePrimitive.Root>
  );
}

function UserActionBar() {
  return (
    <ActionBarPrimitive.Root
      hideWhenRunning
      autohide="not-last"
      className="flex flex-col items-end"
    >
      <ActionBarPrimitive.Edit asChild>
        <TooltipIconButton tooltip="Edit" className="p-4">
          <PencilIcon />
        </TooltipIconButton>
      </ActionBarPrimitive.Edit>
    </ActionBarPrimitive.Root>
  );
}

function EditComposer() {
  return (
    <MessagePrimitive.Root className="mx-auto flex w-full max-w-[var(--thread-max-width)] flex-col px-2 py-3">
      <ComposerPrimitive.Root className="ml-auto flex w-full max-w-[85%] flex-col rounded-2xl bg-muted">
        <ComposerPrimitive.Input
          className="min-h-14 w-full resize-none bg-transparent p-4 text-sm text-foreground outline-none"
          autoFocus
        />
        <div className="mx-3 mb-3 flex items-center gap-2 self-end">
          <ComposerPrimitive.Cancel asChild>
            <Button variant="ghost" size="sm">
              Cancel
            </Button>
          </ComposerPrimitive.Cancel>
          <ComposerPrimitive.Send asChild>
            <Button size="sm">Update</Button>
          </ComposerPrimitive.Send>
        </div>
      </ComposerPrimitive.Root>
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
        <MessagePrimitive.Parts
          components={{
            Text: MarkdownText,
            tools: {
              by_name: { [SET_CHAT_NAME_TOOL]: HiddenTool },
              Fallback: ToolFallback,
            },
            Reasoning,
            ReasoningGroup,
          }}
        />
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
    </MessagePrimitive.Root>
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
