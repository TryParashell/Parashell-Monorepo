"use client";

import { createResumableSessionStorage } from "@assistant-ui/react-ai-sdk";

import { createStartupResumableStorage } from "./resumable-client-storage";

export const resumableStorage = createStartupResumableStorage(
  createResumableSessionStorage(),
);

export function clearPendingResumableStream(): void {
  resumableStorage.clear();
}
