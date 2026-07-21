"use client";

import * as React from "react";
import { format } from "date-fns";
import { TriangleAlert } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { CopyButton } from "@/components/copy-button";
import { ModelLogo } from "@/components/model-logo";
import { modelLabel } from "@/lib/model-format";
import type {
  ChatRow,
  CompletionRow,
  CompletionsView,
} from "@/lib/completions";

const PAGE_SIZE_OPTIONS = [10, 25, 50, 100];
const DEFAULT_PAGE_SIZE = 50;

type CompletionsData = {
  view: "completions";
  rows: CompletionRow[];
  total: number;
  page: number;
  pageSize: number;
  pageCount: number;
};

type ChatsData = {
  view: "chats";
  rows: ChatRow[];
  total: number;
  page: number;
  pageSize: number;
  pageCount: number;
};

type PageData = CompletionsData | ChatsData;

const tokenFormatter = new Intl.NumberFormat("en-US");

function isBlankRow(row: {
  inputTokens: number | null;
  outputTokens: number | null;
  costUsd: number | null;
}): boolean {
  return (
    row.inputTokens === null &&
    row.outputTokens === null &&
    row.costUsd === null
  );
}

function formatTokens(value: number | null): string {
  if (value === null || value === undefined) {
    return "—";
  }
  return tokenFormatter.format(value);
}

function formatCost(value: number | null): string {
  if (value === null || value === undefined) {
    return "—";
  }
  const decimals = value !== 0 && Math.abs(value) < 0.01 ? 6 : 4;
  return `$${value.toFixed(decimals)}`;
}

function formatTime(iso: string): string {
  return format(new Date(iso), "MMM d, yyyy HH:mm");
}

function ModelCell({ model }: { model: string | null }) {
  if (!model) {
    return <span className="text-muted-foreground">—</span>;
  }
  return (
    <div className="flex items-center gap-2">
      <ModelLogo model={model} />
      <span className="truncate">{modelLabel(model)}</span>
    </div>
  );
}

export function CompletionsTable() {
  const [view, setView] = React.useState<CompletionsView>("completions");
  const [page, setPage] = React.useState(1);
  const [pageSize, setPageSize] = React.useState(DEFAULT_PAGE_SIZE);
  const [data, setData] = React.useState<PageData | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    const controller = new AbortController();
    let active = true;

    async function load() {
      setLoading(true);
      setError(null);
      try {
        const params = new URLSearchParams({
          view,
          page: String(page),
          pageSize: String(pageSize),
        });
        const response = await fetch(`/api/completions?${params.toString()}`, {
          signal: controller.signal,
        });
        if (!response.ok) {
          throw new Error(`Request failed (${response.status})`);
        }
        const payload = (await response.json()) as PageData;
        if (active) {
          setData(payload);
        }
      } catch (err) {
        if (controller.signal.aborted || !active) {
          return;
        }
        setError(
          err instanceof Error ? err.message : "Failed to load completions",
        );
      } finally {
        if (active) {
          setLoading(false);
        }
      }
    }

    load();

    return () => {
      active = false;
      controller.abort();
    };
  }, [view, page, pageSize]);

  const columnCount = 6;
  const visibleRows = React.useMemo(
    () => (data ? data.rows.filter((row) => !isBlankRow(row)) : []),
    [data],
  );
  const currentPage = data?.page ?? page;
  const pageCount = data?.pageCount ?? 1;
  const total = data?.total ?? 0;

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Tabs
          value={view}
          onValueChange={(value) => {
            setView(value as CompletionsView);
            setPage(1);
          }}
        >
          <TabsList>
            <TabsTrigger value="completions">Completions</TabsTrigger>
            <TabsTrigger value="chats">Chats</TabsTrigger>
          </TabsList>
        </Tabs>
        <div className="flex items-center gap-2">
          <span className="text-xs text-muted-foreground">Rows per page</span>
          <Select
            value={String(pageSize)}
            onValueChange={(value) => {
              setPageSize(Number(value));
              setPage(1);
            }}
          >
            <SelectTrigger className="w-[84px]" size="sm">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              {PAGE_SIZE_OPTIONS.map((option) => (
                <SelectItem key={option} value={String(option)}>
                  {option}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
      </div>

      {error ? (
        <Alert variant="destructive">
          <TriangleAlert />
          <AlertTitle>Unable to load completions</AlertTitle>
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      ) : (
        <div className="overflow-hidden rounded-lg border border-border">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Time</TableHead>
                <TableHead>Model</TableHead>
                <TableHead className="text-right">Input tokens</TableHead>
                <TableHead className="text-right">Output tokens</TableHead>
                <TableHead className="text-right">Cost</TableHead>
                <TableHead className="text-right">
                  {view === "completions" ? "Completion ID" : "Chat ID"}
                </TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {loading ? (
                Array.from({ length: 6 }).map((_, index) => (
                  <TableRow key={index}>
                    {Array.from({ length: columnCount }).map((__, cell) => (
                      <TableCell key={cell}>
                        <Skeleton className="h-4 w-full" />
                      </TableCell>
                    ))}
                  </TableRow>
                ))
              ) : !data || visibleRows.length === 0 ? (
                <TableRow>
                  <TableCell
                    colSpan={columnCount}
                    className="h-24 text-center text-sm text-muted-foreground"
                  >
                    No {view} found.
                  </TableCell>
                </TableRow>
              ) : data.view === "completions" ? (
                (visibleRows as CompletionRow[]).map((row) => (
                  <TableRow key={`${row.chatId}:${row.id}`}>
                    <TableCell className="whitespace-nowrap text-muted-foreground">
                      {formatTime(row.createdAt)}
                    </TableCell>
                    <TableCell className="max-w-[240px]">
                      <ModelCell model={row.model} />
                    </TableCell>
                    <TableCell className="text-right tabular-nums">
                      {formatTokens(row.inputTokens)}
                    </TableCell>
                    <TableCell className="text-right tabular-nums">
                      {formatTokens(row.outputTokens)}
                    </TableCell>
                    <TableCell className="text-right tabular-nums">
                      {formatCost(row.costUsd)}
                    </TableCell>
                    <TableCell className="text-right">
                      <CopyButton value={row.id} label="completion ID" />
                    </TableCell>
                  </TableRow>
                ))
              ) : (
                (visibleRows as ChatRow[]).map((row) => (
                  <TableRow key={row.chatId}>
                    <TableCell className="whitespace-nowrap text-muted-foreground">
                      {formatTime(row.createdAt)}
                    </TableCell>
                    <TableCell className="max-w-[240px]">
                      <ModelCell model={row.model} />
                    </TableCell>
                    <TableCell className="text-right tabular-nums">
                      {formatTokens(row.inputTokens)}
                    </TableCell>
                    <TableCell className="text-right tabular-nums">
                      {formatTokens(row.outputTokens)}
                    </TableCell>
                    <TableCell className="text-right tabular-nums">
                      {formatCost(row.costUsd)}
                    </TableCell>
                    <TableCell className="text-right">
                      <CopyButton value={row.chatId} label="chat ID" />
                    </TableCell>
                  </TableRow>
                ))
              )}
            </TableBody>
          </Table>
        </div>
      )}

      <div className="flex items-center justify-between">
        <p className="text-xs text-muted-foreground">
          {total} {view === "completions" ? "completion" : "chat"}
          {total === 1 ? "" : "s"}
        </p>
        <div className="flex items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            disabled={loading || currentPage <= 1}
            onClick={() => setPage((prev) => Math.max(1, prev - 1))}
          >
            Previous
          </Button>
          <span className="text-xs text-muted-foreground">
            Page {currentPage} of {pageCount}
          </span>
          <Button
            variant="outline"
            size="sm"
            disabled={loading || currentPage >= pageCount}
            onClick={() => setPage((prev) => prev + 1)}
          >
            Next
          </Button>
        </div>
      </div>
    </div>
  );
}
