"use client";

import { useState, useEffect, useCallback } from "react";
import { ArrowLeftIcon, Trash2Icon, ArrowRightIcon } from "lucide-react";
import {
  getAllChats,
  deleteChat,
  loadChat,
  type ChatHistoryEntry,
} from "@/lib/chat-history";

interface ChatHistoryProps {
  onClose: () => void;
  onSelectChat: (entry: ChatHistoryEntry) => void;
}

function formatDateTime(iso: string): string {
  const date = new Date(iso);
  const now = new Date();
  const diffMs = now.getTime() - date.getTime();
  const diffDays = Math.floor(diffMs / (1000 * 60 * 60 * 24));

  const timeStr = date.toLocaleTimeString(undefined, {
    hour: "2-digit",
    minute: "2-digit",
  });

  if (diffDays === 0) return `Today at ${timeStr}`;
  if (diffDays === 1) return `Yesterday at ${timeStr}`;
  if (diffDays < 7) return `${diffDays} days ago at ${timeStr}`;

  return (
    date.toLocaleDateString(undefined, {
      month: "short",
      day: "numeric",
      year: date.getFullYear() !== now.getFullYear() ? "numeric" : undefined,
    }) + ` at ${timeStr}`
  );
}

export function ChatHistory({ onClose, onSelectChat }: ChatHistoryProps) {
  const [chats, setChats] = useState<ChatHistoryEntry[]>([]);
  const [isLoading, setIsLoading] = useState(true);

  const refreshChats = useCallback(async () => {
    setIsLoading(true);
    const result = await getAllChats();
    setChats(result);
    setIsLoading(false);
  }, []);

  useEffect(() => {
    refreshChats();
  }, [refreshChats]);

  const handleDelete = useCallback(
    async (id: string) => {
      await deleteChat(id);
      await refreshChats();
    },
    [refreshChats],
  );

  const handleOpen = useCallback(
    async (chat: ChatHistoryEntry) => {
      const loaded = await loadChat(chat.id);
      if (loaded) {
        onSelectChat({
          ...chat,
          title: loaded.title,
          rawMessages: loaded.messages,
        });
      }
    },
    [onSelectChat],
  );

  return (
    <div className="flex h-full w-full flex-col bg-background">
      <div className="flex w-full justify-center px-4 pt-3 pb-1">
        <div className="flex w-full max-w-[56rem] items-center gap-3 rounded-xl border border-border bg-card px-4 py-2">
          <button
            onClick={onClose}
            className="flex shrink-0 items-center justify-center rounded-lg p-1.5 text-muted-foreground transition-colors hover:bg-muted hover:text-foreground"
            aria-label="Back to chat"
          >
            <ArrowLeftIcon className="size-4" />
          </button>
          <span className="text-sm font-semibold text-foreground">
            Chat History
          </span>
        </div>
      </div>

      <div className="flex-1 overflow-y-auto px-4 py-4">
        <div className="mx-auto w-full max-w-[56rem]">
          {isLoading ? (
            <div className="flex items-center justify-center py-20 text-muted-foreground">
              <span className="text-sm">Loading...</span>
            </div>
          ) : chats.length === 0 ? (
            <div className="flex flex-col items-center justify-center py-20 text-muted-foreground">
              <span className="text-lg font-medium">No chat history yet</span>
              <span className="mt-1 text-sm">
                Your conversations will appear here once you start chatting.
              </span>
            </div>
          ) : (
            <div className="flex flex-col gap-2">
              {chats.map((chat) => (
                <div
                  key={chat.id}
                  className="group flex items-center justify-between rounded-xl border border-border bg-card px-4 py-3 transition-colors hover:bg-muted/50"
                >
                  <div className="min-w-0 flex-1">
                    <div className="truncate text-sm font-medium text-foreground">
                      {chat.title}
                    </div>
                    <div className="mt-0.5 text-xs text-muted-foreground">
                      {formatDateTime(chat.updatedAt)}
                      {" · "}
                      {chat.messageCount} message
                      {chat.messageCount !== 1 ? "s" : ""}
                    </div>
                  </div>
                  <div className="ml-3 flex shrink-0 items-center gap-1">
                    <button
                      onClick={() => handleOpen(chat)}
                      className="flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium text-foreground transition-colors hover:bg-accent"
                      aria-label={`Open chat: ${chat.title}`}
                    >
                      Open
                      <ArrowRightIcon className="size-3" />
                    </button>
                    <button
                      onClick={() => handleDelete(chat.id)}
                      className="flex items-center justify-center rounded-lg p-1.5 text-muted-foreground transition-colors hover:bg-destructive/10 hover:text-destructive"
                      aria-label={`Delete chat: ${chat.title}`}
                    >
                      <Trash2Icon className="size-4" />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
