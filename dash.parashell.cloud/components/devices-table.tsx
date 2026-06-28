"use client";

import { useMemo, useState } from "react";
import { format, formatDistanceToNow } from "date-fns";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { RevokeSessionButton } from "@/components/revoke-session-button";
import type { DeviceSession } from "@/lib/sessions";

const PAGE_SIZE = 5;

export function DevicesTable({
  sessions,
  currentSessionId,
}: {
  sessions: DeviceSession[];
  currentSessionId: string;
}) {
  const [query, setQuery] = useState("");
  const [page, setPage] = useState(1);

  const filtered = useMemo(() => {
    const normalized = query.trim().toLowerCase();
    if (!normalized) {
      return sessions;
    }
    return sessions.filter(
      (session) =>
        session.application.toLowerCase().includes(normalized) ||
        (session.ipAddress ?? "").toLowerCase().includes(normalized),
    );
  }, [sessions, query]);

  const pageCount = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
  const currentPage = Math.min(page, pageCount);
  const start = (currentPage - 1) * PAGE_SIZE;
  const visible = filtered.slice(start, start + PAGE_SIZE);

  return (
    <div className="flex flex-col gap-4">
      <Input
        type="search"
        placeholder="Search by device or IP address"
        value={query}
        onChange={(event) => {
          setQuery(event.target.value);
          setPage(1);
        }}
        className="sm:max-w-xs"
      />
      <div className="overflow-hidden rounded-lg border border-border">
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Application</TableHead>
              <TableHead>Last active</TableHead>
              <TableHead>First active</TableHead>
              <TableHead className="text-right">Actions</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {visible.length === 0 ? (
              <TableRow>
                <TableCell
                  colSpan={4}
                  className="h-24 text-center text-sm text-muted-foreground"
                >
                  No devices found.
                </TableCell>
              </TableRow>
            ) : (
              visible.map((session) => {
                const isCurrent = session.id === currentSessionId;
                const deviceLabel = session.ipAddress
                  ? `${session.application} (${session.ipAddress})`
                  : session.application;
                return (
                  <TableRow key={session.id}>
                    <TableCell>
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="text-foreground">
                          {session.application}
                        </span>
                        <span className="text-muted-foreground">
                          {session.ipAddress ?? "Unknown IP"}
                        </span>
                        {isCurrent && (
                          <Badge variant="secondary">This device</Badge>
                        )}
                      </div>
                    </TableCell>
                    <TableCell className="text-muted-foreground">
                      {formatDistanceToNow(new Date(session.lastActiveAt), {
                        addSuffix: true,
                      })}
                    </TableCell>
                    <TableCell className="text-muted-foreground">
                      {format(new Date(session.firstActiveAt), "MMM d, yyyy")}
                    </TableCell>
                    <TableCell className="text-right">
                      {isCurrent ? (
                        <span className="text-sm text-muted-foreground">
                          Current session
                        </span>
                      ) : (
                        <RevokeSessionButton
                          sessionId={session.id}
                          deviceLabel={deviceLabel}
                        />
                      )}
                    </TableCell>
                  </TableRow>
                );
              })
            )}
          </TableBody>
        </Table>
      </div>
      <div className="flex items-center justify-between">
        <p className="text-xs text-muted-foreground">
          {filtered.length} device{filtered.length === 1 ? "" : "s"}
        </p>
        <div className="flex items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            disabled={currentPage <= 1}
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
            disabled={currentPage >= pageCount}
            onClick={() => setPage((prev) => Math.min(pageCount, prev + 1))}
          >
            Next
          </Button>
        </div>
      </div>
    </div>
  );
}
