import { create } from "zustand";

import { extractReadableError } from "@/lib/error-message";
import {
  DEFAULT_CREDIT_MESSAGE,
  isInsufficientCreditsError,
  stripCreditMarker,
} from "@/lib/billing-error";

export const ERROR_TOAST_MESSAGE_LIMIT = 100;
export const ERROR_TOAST_DURATION_MS = 5000;

export type ErrorToastAction = {
  label: string;
  kind: "upgrade";
};

export type ErrorToast = {
  id: string;
  title: string;
  message: string;
  action?: ErrorToastAction;
  persistent?: boolean;
};

type ErrorToastStore = {
  toasts: ErrorToast[];
  pushError: (error: unknown) => string;
  pushMessage: (title: string, message: string) => string;
  dismiss: (id: string) => void;
  clear: () => void;
};

type UnknownRecord = Record<string, unknown>;

function isRecord(value: unknown): value is UnknownRecord {
  return typeof value === "object" && value !== null;
}

function humanizeName(name: string): string {
  const withoutError = name.replace(/Error$/u, "");
  const spaced = withoutError
    .replace(/([a-z0-9])([A-Z])/gu, "$1 $2")
    .replace(/[_-]+/gu, " ")
    .trim();
  if (spaced.length === 0) return "Something went wrong";
  return spaced.charAt(0).toUpperCase() + spaced.slice(1);
}

function deriveTitle(error: unknown): string {
  if (isRecord(error)) {
    const status = error.statusCode ?? error.status;
    if (typeof status === "number") {
      return `Request failed (${status})`;
    }
    const name = error.name;
    if (typeof name === "string" && name.length > 0 && name !== "Error") {
      return humanizeName(name);
    }
  }
  if (error instanceof Error && error.name && error.name !== "Error") {
    return humanizeName(error.name);
  }
  return "Something went wrong";
}

function normalizeMessage(message: string): string {
  const collapsed = message.replace(/\s+/gu, " ").trim();
  if (collapsed.length <= ERROR_TOAST_MESSAGE_LIMIT) {
    return collapsed;
  }
  return `${collapsed.slice(0, ERROR_TOAST_MESSAGE_LIMIT).trimEnd()}\u2026`;
}

function createId(): string {
  if (
    typeof globalThis.crypto !== "undefined" &&
    typeof globalThis.crypto.randomUUID === "function"
  ) {
    return globalThis.crypto.randomUUID();
  }
  return `error-${Date.now()}-${Math.random().toString(36).slice(2)}`;
}

export const useErrorToastStore = create<ErrorToastStore>((set) => ({
  toasts: [],

  pushError: (error) => {
    const extracted = extractReadableError(error);
    if (
      isInsufficientCreditsError(error) ||
      isInsufficientCreditsError(extracted)
    ) {
      const cleaned = stripCreditMarker(extracted).replace(/\s+/gu, " ").trim();
      const id = createId();
      const toast: ErrorToast = {
        id,
        title: "Out of credits",
        message: cleaned.length > 0 ? cleaned : DEFAULT_CREDIT_MESSAGE,
        action: { label: "Upgrade plan", kind: "upgrade" },
        persistent: true,
      };
      set((state) => ({ toasts: [...state.toasts, toast] }));
      return id;
    }

    const id = createId();
    const toast: ErrorToast = {
      id,
      title: deriveTitle(error),
      message: normalizeMessage(extracted),
    };
    set((state) => ({ toasts: [...state.toasts, toast] }));
    return id;
  },

  pushMessage: (title, message) => {
    const id = createId();
    const toast: ErrorToast = {
      id,
      title,
      message: normalizeMessage(message),
    };
    set((state) => ({ toasts: [...state.toasts, toast] }));
    return id;
  },

  dismiss: (id) => {
    set((state) => ({
      toasts: state.toasts.filter((toast) => toast.id !== id),
    }));
  },

  clear: () => {
    set({ toasts: [] });
  },
}));
