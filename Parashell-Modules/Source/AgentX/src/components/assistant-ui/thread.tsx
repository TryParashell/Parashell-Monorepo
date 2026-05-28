"use client";

import { useState, useRef, useEffect, useCallback } from "react";
import {
  ArrowDownIcon,
  ArrowUpIcon,
  CheckIcon,
  ChevronLeftIcon,
  ChevronRightIcon,
  ClockIcon,
  CopyIcon,
  DownloadIcon,
  LoaderIcon,
  PencilIcon,
  PlusIcon,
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
  useThread,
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
import { cn } from "@/lib/utils";
import {
  saveChat,
  generateChatId,
  type ChatHistoryEntry,
} from "@/lib/chat-history";
import { saveAttachment } from "@/lib/chat-db-local";
import { useModel } from "@/lib/model-context";
import { ModelSelector } from "@/components/assistant-ui/model-selector";

interface ThreadProps {
  onOpenHistory: () => void;
  onNewChat: () => void;
  restoredChat: ChatHistoryEntry | null;
  onRestoredChatConsumed: () => void;
}

export function Thread({
  onOpenHistory,
  onNewChat,
  restoredChat,
  onRestoredChatConsumed,
}: ThreadProps) {
  return (
    <ThreadPrimitive.Root
      className="flex h-full flex-col bg-background text-sm"
      style={{
        "--thread-max-width": "56rem",
        "--accent-color": "#171717",
        "--accent-foreground": "#ffffff",
      } as React.CSSProperties}
    >
      <ThreadTopBar
        onOpenHistory={onOpenHistory}
        onNewChat={onNewChat}
        restoredChat={restoredChat}
        onRestoredChatConsumed={onRestoredChatConsumed}
      />
      <ThreadPrimitive.Viewport
        turnAnchor="top"
        className="relative flex flex-1 flex-col overflow-x-auto overflow-y-scroll scroll-smooth px-4 pt-4"
      >
        <AuiIf condition={(s) => s.thread.isEmpty}>
          <ThreadWelcome />
        </AuiIf>

        <ThreadPrimitive.Messages
          components={{
            UserMessage,
            EditComposer,
            AssistantMessage,
          }}
        />

        <ThreadPrimitive.ViewportFooter className="sticky bottom-0 mx-auto mt-auto flex w-full max-w-[var(--thread-max-width)] flex-col gap-4 overflow-visible rounded-t-3xl bg-background pb-4">
          <ThreadScrollToBottom />
          <Composer />
        </ThreadPrimitive.ViewportFooter>
      </ThreadPrimitive.Viewport>
    </ThreadPrimitive.Root>
  );
}

function ThreadWelcome() {
  return (
    <div className="mx-auto my-auto flex w-full max-w-[var(--thread-max-width)] flex-grow flex-col">
      <div className="flex w-full flex-grow flex-col items-center justify-center">
        <div className="flex size-full flex-col justify-center px-8">
          <div className="text-2xl font-semibold">Parashell</div>
          <div className="text-2xl text-muted-foreground/65">
            What are you working on today?
          </div>
        </div>
      </div>
    </div>
  );
}

function Composer() {
  const { model, setModel } = useModel();

  return (
    <ComposerPrimitive.Root className="relative flex w-full flex-col">
      <ComposerPrimitive.AttachmentDropzone className="flex w-full flex-col rounded-xl border border-input bg-background px-1 pt-2 outline-none transition-shadow has-[textarea:focus-visible]:border-ring has-[textarea:focus-visible]:ring-2 has-[textarea:focus-visible]:ring-ring/20 data-[dragging=true]:border-ring data-[dragging=true]:border-dashed data-[dragging=true]:bg-accent/50">
        <ComposerAttachments />
        <ComposerPrimitive.Input
          placeholder="Send a message..."
          className="mb-1 max-h-32 min-h-14 w-full resize-none bg-transparent px-4 pt-2 pb-3 text-sm outline-none placeholder:text-muted-foreground focus-visible:ring-0"
          rows={1}
          autoFocus
          aria-label="Message input"
        />
        <div className="relative mx-2 mb-2 flex items-center justify-between">
          <div className="flex items-center gap-1">
            <ComposerAddAttachment />
            <ModelSelector selectedModel={model} onModelChange={setModel} />
          </div>
          <ComposerSendOrCancel />
        </div>
      </ComposerPrimitive.AttachmentDropzone>
    </ComposerPrimitive.Root>
  );
}

function ComposerSendOrCancel() {
  return (
    <>
      <AuiIf condition={(s) => !s.thread.isRunning}>
        <ComposerPrimitive.Send asChild>
          <TooltipIconButton
            tooltip="Send message"
            side="bottom"
            variant="default"
            size="icon"
            className="size-8 rounded-full"
            style={{
              backgroundColor: "var(--accent-color)",
              color: "var(--accent-foreground)",
            }}
            aria-label="Send message"
          >
            <ArrowUpIcon className="size-4" />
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
            style={{
              backgroundColor: "var(--accent-color)",
              color: "var(--accent-foreground)",
            }}
            aria-label="Stop generating"
          >
            <SquareIcon className="size-3 fill-current" />
          </Button>
        </ComposerPrimitive.Cancel>
      </AuiIf>
    </>
  );
}

function ThreadScrollToBottom() {
  return (
    <ThreadPrimitive.ScrollToBottom asChild>
      <TooltipIconButton
        tooltip="Scroll to bottom"
        variant="outline"
        className="absolute -top-12 z-10 self-center rounded-full p-4 disabled:invisible"
      >
        <ArrowDownIcon />
      </TooltipIconButton>
    </ThreadPrimitive.ScrollToBottom>
  );
}

function UserMessage() {
  return (
    <MessagePrimitive.Root
      className="mx-auto grid w-full max-w-[var(--thread-max-width)] auto-rows-auto grid-cols-[minmax(72px,1fr)_auto] content-start gap-y-2 px-2 py-2 fade-in slide-in-from-bottom-1 animate-in duration-150"
      data-role="user"
    >
      <UserMessageAttachments />

      <div className="relative col-start-2 min-w-0">
        <div className="rounded-xl bg-muted px-4 py-2.5 break-words text-foreground">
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
      <ComposerPrimitive.Root className="ml-auto flex w-full max-w-[85%] flex-col rounded-xl bg-muted">
        <ComposerPrimitive.Input
          className="min-h-14 w-full resize-none bg-transparent p-4 text-foreground text-sm outline-none"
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
      className="relative mx-auto w-full max-w-[var(--thread-max-width)] py-2 fade-in slide-in-from-bottom-1 animate-in duration-150"
      data-role="assistant"
    >
      <div className="break-words px-2 leading-relaxed text-foreground">
        <MessagePrimitive.Parts
          components={{
            Text: MarkdownText,
            tools: { Fallback: ToolFallback },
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
            <span className="text-sm">Pondering...</span>
          </div>
        </AuiIf>
      </div>

      <div className="mt-1 ml-2 flex min-h-6 items-center">
        <BranchPicker />
        <AssistantActionBar />
      </div>

      <AuiIf condition={(s) => !s.thread.isRunning}>
        <div className="mt-4 flex flex-wrap gap-2">
          <ThreadPrimitive.Suggestion
            prompt="Tell me more"
            className="rounded-full border bg-background px-3 py-1 text-sm hover:bg-muted"
          >
            Tell me more
          </ThreadPrimitive.Suggestion>
          <ThreadPrimitive.Suggestion
            prompt="Can you explain differently?"
            className="rounded-full border bg-background px-3 py-1 text-sm hover:bg-muted"
          >
            Explain differently
          </ThreadPrimitive.Suggestion>
        </div>
      </AuiIf>
    </MessagePrimitive.Root>
  );
}

function MessageError() {
  return (
    <MessagePrimitive.Error>
      <ErrorPrimitive.Root className="mt-2 rounded-md border border-destructive bg-destructive/10 p-3 text-destructive text-sm dark:bg-destructive/5 dark:text-red-200">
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
      <ActionBarPrimitive.ExportMarkdown asChild>
        <TooltipIconButton tooltip="Export as Markdown">
          <DownloadIcon />
        </TooltipIconButton>
      </ActionBarPrimitive.ExportMarkdown>
      <ActionBarPrimitive.Reload asChild>
        <TooltipIconButton tooltip="Refresh">
          <RefreshCwIcon />
        </TooltipIconButton>
      </ActionBarPrimitive.Reload>
    </ActionBarPrimitive.Root>
  );
}

function BranchPicker({ className, ...rest }: { className?: string }) {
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

function generateTitleFromMessage(text: string): string {
  const words = text.trim().split(/\s+/).slice(0, 3).join(" ");
  if (words.length <= 33) return words;
  return words.slice(0, 33).trimEnd();
}

function threadMessagesToUIMessages(
  messages: {
    id: string;
    role: string;
    content: readonly {
      type: string;
      text?: string;
      image?: string;
      url?: string;
      mediaType?: string;
      name?: string;
    }[];
  }[],
): import("ai").UIMessage[] {
  return messages
    .filter((m) => m.role === "user" || m.role === "assistant")
    .map((m) => ({
      id: m.id,
      role: m.role as "user" | "assistant",
      parts: m.content
        .map((p) => {
          if (p.type === "text" && p.text) {
            return { type: "text" as const, text: p.text };
          }
          if ((p.type === "image" || p.type === "file") && (p.url || p.image)) {
            return {
              type: "file" as const,
              mediaType: p.mediaType || "application/octet-stream",
              url: p.url || p.image || "",
              filename: p.name,
            };
          }
          return null;
        })
        .filter((p): p is NonNullable<typeof p> => p !== null),
    }));
}

function dataUrlToBlob(dataUrl: string): { blob: Blob; ext: string } {
  const match = dataUrl.match(/^data:([^;]+);base64,(.+)$/);
  if (!match) return { blob: new Blob(), ext: "" };
  const mime = match[1];
  const b64 = match[2];
  const bytes = Uint8Array.from(atob(b64), (c) => c.charCodeAt(0));
  const extMap: Record<string, string> = {
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "image/gif": ".gif",
    "image/webp": ".webp",
    "image/svg+xml": ".svg",
    "application/pdf": ".pdf",
    "text/plain": ".txt",
  };
  return { blob: new Blob([bytes], { type: mime }), ext: extMap[mime] || "" };
}

async function persistAttachmentsLocally(
  chatId: string,
  messages: import("ai").UIMessage[],
): Promise<import("ai").UIMessage[]> {
  const result: import("ai").UIMessage[] = [];

  for (const msg of messages) {
    const newParts: import("ai").UIMessage["parts"] = [];
    for (const part of msg.parts) {
      if (
        part.type === "file" &&
        "url" in part &&
        typeof part.url === "string" &&
        part.url.startsWith("data:")
      ) {
        const { blob, ext } = dataUrlToBlob(part.url);
        const filename =
          ("filename" in part && typeof part.filename === "string"
            ? part.filename
            : `attachment_${Date.now()}${ext}`) || `attachment_${Date.now()}${ext}`;

        const mediaType =
          "mediaType" in part && typeof part.mediaType === "string"
            ? part.mediaType
            : "application/octet-stream";

        try {
          const key = await saveAttachment(chatId, filename, blob, mediaType);
          newParts.push({
            type: "file" as const,
            mediaType,
            url: `idb://${key}`,
            filename,
          } as import("ai").UIMessage["parts"][number]);
        } catch {
          newParts.push(part);
        }
      } else {
        newParts.push(part);
      }
    }
    result.push({ ...msg, parts: newParts });
  }

  return result;
}

interface ThreadTopBarProps {
  onOpenHistory: () => void;
  onNewChat: () => void;
  restoredChat: ChatHistoryEntry | null;
  onRestoredChatConsumed: () => void;
}

function ThreadTopBar({
  onOpenHistory,
  onNewChat,
  restoredChat,
  onRestoredChatConsumed,
}: ThreadTopBarProps) {
  const [title, setTitle] = useState(() =>
    restoredChat ? restoredChat.title : "New Chat",
  );
  const [isEditing, setIsEditing] = useState(false);
  const [editValue, setEditValue] = useState("");
  const [hasAutoGenerated, setHasAutoGenerated] = useState(
    () => !!restoredChat,
  );
  const [isHovered, setIsHovered] = useState(false);
  const [chatId, setChatId] = useState(() =>
    restoredChat ? restoredChat.id : generateChatId(),
  );
  const inputRef = useRef<HTMLInputElement>(null);
  const titleRef = useRef(title);
  titleRef.current = title;
  const chatIdRef = useRef(chatId);
  chatIdRef.current = chatId;

  const messages = useThread((state) => state.messages);
  const messagesRef = useRef(messages);
  messagesRef.current = messages;

  useEffect(() => {
    if (restoredChat) {
      onRestoredChatConsumed();
    }
  }, [restoredChat, onRestoredChatConsumed]);

  const firstUserMessageText = useThread((state) => {
    const firstUserMsg = state.messages.find((m) => m.role === "user");
    if (!firstUserMsg) return null;
    const textPart = firstUserMsg.content.find((p) => p.type === "text");
    if (!textPart || textPart.type !== "text") return null;
    return textPart.text;
  });

  useEffect(() => {
    if (firstUserMessageText && !hasAutoGenerated) {
      const newTitle = generateTitleFromMessage(firstUserMessageText);
      setTitle(newTitle);
      setHasAutoGenerated(true);
    }
  }, [firstUserMessageText, hasAutoGenerated]);

  useEffect(() => {
    if (messages.length === 0) return;
    const rawMessages = threadMessagesToUIMessages(
      messages as unknown as {
        id: string;
        role: string;
        content: readonly {
          type: string;
          text?: string;
          image?: string;
          url?: string;
          mediaType?: string;
          name?: string;
        }[];
      }[],
    );
    if (rawMessages.length === 0) return;

    persistAttachmentsLocally(chatIdRef.current, rawMessages).then(
      (rewritten) => {
        saveChat(chatIdRef.current, titleRef.current, rewritten);
      },
    );
  }, [messages]);

  const startEditing = useCallback(() => {
    setEditValue(title);
    setIsEditing(true);
  }, [title]);

  const confirmEdit = useCallback(() => {
    const trimmed = editValue.trim();
    if (trimmed.length > 0) {
      const newTitle =
        trimmed.length <= 33 ? trimmed : trimmed.slice(0, 33).trimEnd();
      setTitle(newTitle);
      titleRef.current = newTitle;

      const rawMessages = threadMessagesToUIMessages(
        messagesRef.current as unknown as {
          id: string;
          role: string;
          content: readonly {
            type: string;
            text?: string;
            image?: string;
            url?: string;
            mediaType?: string;
            name?: string;
          }[];
        }[],
      );
      if (rawMessages.length > 0) {
        saveChat(chatIdRef.current, newTitle, rawMessages);
      }
    }
    setIsEditing(false);
  }, [editValue]);

  const cancelEdit = useCallback(() => {
    setIsEditing(false);
  }, []);

  useEffect(() => {
    if (isEditing && inputRef.current) {
      inputRef.current.focus();
      inputRef.current.select();
    }
  }, [isEditing]);

  return (
    <div className="flex w-full justify-center px-4 pt-3 pb-1">
      <div className="flex w-full max-w-[var(--thread-max-width)] items-center justify-between rounded-xl border border-border bg-card px-4 py-2">
        <div
          className="group flex min-w-0 flex-1 items-center gap-2"
          onMouseEnter={() => setIsHovered(true)}
          onMouseLeave={() => setIsHovered(false)}
        >
          {isEditing ? (
            <input
              ref={inputRef}
              type="text"
              value={editValue}
              onChange={(e) => setEditValue(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter") confirmEdit();
                if (e.key === "Escape") cancelEdit();
              }}
              onBlur={confirmEdit}
              maxLength={33}
              className="min-w-0 flex-1 rounded-md border border-input bg-background px-2 py-0.5 text-sm font-semibold text-foreground outline-none focus:border-ring focus:ring-1 focus:ring-ring/20"
              aria-label="Edit chat title"
            />
          ) : (
            <>
              <span className="truncate text-sm font-semibold text-foreground">
                {title}
              </span>
              {isHovered && (
                <button
                  onClick={startEditing}
                  className="flex shrink-0 items-center justify-center rounded-md p-1 text-muted-foreground transition-colors hover:bg-muted hover:text-foreground"
                  aria-label="Edit chat title"
                >
                  <PencilIcon className="size-3.5" />
                </button>
              )}
            </>
          )}
        </div>
        <div className="flex shrink-0 items-center gap-1">
          <TooltipIconButton
              tooltip="New chat"
              variant="ghost"
              className="size-8 rounded-lg"
              aria-label="Start new chat"
              onClick={onNewChat}
            >
              <PlusIcon className="size-4" />
            </TooltipIconButton>
          <TooltipIconButton
            tooltip="History"
            variant="ghost"
            className="size-8 rounded-lg"
            aria-label="Chat history"
            onClick={onOpenHistory}
          >
            <ClockIcon className="size-4" />
          </TooltipIconButton>
        </div>
      </div>
    </div>
  );
}
