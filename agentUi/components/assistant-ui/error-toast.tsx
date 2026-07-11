"use client";

import * as React from "react";
import { Warning } from "@phosphor-icons/react/dist/csr/Warning";
import { X } from "@phosphor-icons/react/dist/csr/X";

import {
  ERROR_TOAST_DURATION_MS,
  useErrorToastStore,
  type ErrorToast,
} from "@/lib/error-toast-store";
import { manageAccount } from "@/lib/account-bridge";
import { cn } from "@/lib/utils";

const EXIT_ANIMATION_MS = 320;

function ErrorToastItem({
  toast,
  onDismiss,
}: {
  toast: ErrorToast;
  onDismiss: (id: string) => void;
}) {
  const [leaving, setLeaving] = React.useState(false);
  const [countingDown, setCountingDown] = React.useState(false);
  const autoTimerRef = React.useRef<ReturnType<typeof setTimeout> | null>(null);
  const exitTimerRef = React.useRef<ReturnType<typeof setTimeout> | null>(null);
  const rafRef = React.useRef<number | null>(null);

  const beginLeave = React.useCallback(() => {
    if (exitTimerRef.current !== null) return;
    if (autoTimerRef.current !== null) {
      clearTimeout(autoTimerRef.current);
      autoTimerRef.current = null;
    }
    setLeaving(true);
    exitTimerRef.current = setTimeout(() => {
      onDismiss(toast.id);
    }, EXIT_ANIMATION_MS);
  }, [onDismiss, toast.id]);

  React.useEffect(() => {
    if (toast.persistent) {
      return () => {
        if (exitTimerRef.current !== null) clearTimeout(exitTimerRef.current);
      };
    }
    rafRef.current = requestAnimationFrame(() => setCountingDown(true));
    autoTimerRef.current = setTimeout(beginLeave, ERROR_TOAST_DURATION_MS);
    return () => {
      if (rafRef.current !== null) cancelAnimationFrame(rafRef.current);
      if (autoTimerRef.current !== null) clearTimeout(autoTimerRef.current);
      if (exitTimerRef.current !== null) clearTimeout(exitTimerRef.current);
    };
  }, [beginLeave, toast.persistent]);

  const handleAction = React.useCallback(() => {
    if (toast.action?.kind === "upgrade") {
      manageAccount();
    }
    beginLeave();
  }, [beginLeave, toast.action]);

  return (
    <div
      role="alert"
      aria-live="assertive"
      className={cn(
        "pointer-events-auto overflow-hidden rounded-md border border-destructive bg-destructive/10 text-destructive shadow-md backdrop-blur-sm dark:bg-destructive/5 dark:text-red-200",
        "transition-all duration-300 ease-in",
        leaving
          ? "translate-y-full opacity-0"
          : "animate-in fade-in-0 zoom-in-95 slide-in-from-bottom-4 translate-y-0 opacity-100 duration-200",
      )}
    >
      <div className="flex items-start gap-2.5 px-3 py-2.5">
        <Warning className="mt-0.5 size-4 shrink-0" weight="fill" />
        <div className="flex min-w-0 flex-1 flex-col gap-0.5">
          <span className="text-sm font-medium">{toast.title}</span>
          <span className="text-xs break-words text-destructive/90 dark:text-red-200/80">
            {toast.message}
          </span>
          {toast.action && (
            <button
              type="button"
              onClick={handleAction}
              className="mt-1.5 self-start rounded-sm border border-destructive/40 px-2 py-1 text-xs font-medium text-destructive transition-colors hover:bg-destructive/15 focus-visible:ring-2 focus-visible:ring-destructive/40 focus-visible:outline-none dark:text-red-200 dark:hover:text-red-200"
            >
              {toast.action.label}
            </button>
          )}
        </div>
        <button
          type="button"
          onClick={beginLeave}
          aria-label="Dismiss error"
          className="-mr-1 shrink-0 rounded-sm p-1 text-destructive/80 transition-colors hover:bg-destructive/15 hover:text-destructive focus-visible:ring-2 focus-visible:ring-destructive/40 focus-visible:outline-none dark:text-red-200/80 dark:hover:text-red-200"
        >
          <X className="size-3.5" weight="bold" />
        </button>
      </div>
      {!toast.persistent && (
        <div className="h-1 w-full bg-destructive/15">
          <div
            className="h-full bg-destructive transition-[width] ease-linear dark:bg-red-300"
            style={{
              width: countingDown ? "0%" : "100%",
              transitionDuration: `${ERROR_TOAST_DURATION_MS}ms`,
            }}
          />
        </div>
      )}
    </div>
  );
}

export function ErrorToastViewport() {
  const toasts = useErrorToastStore((s) => s.toasts);
  const dismiss = useErrorToastStore((s) => s.dismiss);

  if (toasts.length === 0) return null;

  return (
    <div className="pointer-events-none absolute inset-x-0 bottom-full z-0 mb-2 flex flex-col gap-2">
      {toasts.map((toast) => (
        <ErrorToastItem key={toast.id} toast={toast} onDismiss={dismiss} />
      ))}
    </div>
  );
}
