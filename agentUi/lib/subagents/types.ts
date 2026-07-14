import type { UIMessage } from "ai";

import type { ReasoningEffortChoice } from "@/lib/model-store";

export const MAX_SUBAGENT_DEPTH = 2;

export const SUBAGENT_STATUSES = [
  "pending",
  "running",
  "waiting",
  "completed",
  "failed",
  "killed",
] as const;

export type SubagentStatus = (typeof SUBAGENT_STATUSES)[number];

export const SUBAGENT_TERMINAL_STATUSES: readonly SubagentStatus[] = [
  "completed",
  "failed",
  "killed",
];

export type SubagentRecord = {
  id: string;
  chatId: string;
  parentSubagentId: string | null;
  depth: number;
  label: string;
  systemPrompt: string;
  userPrompt: string;
  modelId: string;
  reasoningEffort: ReasoningEffortChoice;
  status: SubagentStatus;
  summary: string | null;
  error: string | null;
  createdAt: number;
  updatedAt: number;
};

export type SubagentSpawnInput = {
  id: string;
  chatId: string;
  parentSubagentId: string | null;
  depth: number;
  label: string;
  systemPrompt: string;
  userPrompt: string;
  modelId: string;
  reasoningEffort: ReasoningEffortChoice;
};

export type SubagentPatch = {
  status?: SubagentStatus;
  summary?: string | null;
  error?: string | null;
  label?: string;
};

export type SubagentInjection = {
  id: string;
  subagentId: string;
  content: string;
  consumed: boolean;
  createdAt: number;
};

export type SubagentMessageInput = {
  message: UIMessage;
  parentId: string | null;
};

export type {
  TranscriptThoughtPart as SubagentThoughtPart,
  TranscriptEntry as SubagentTranscriptEntry,
} from "@/lib/subagents/transcript";

export type StoredSubagentMessage = {
  id: string;
  parentId: string | null;
  message: UIMessage;
};

export type SubagentTranscript = {
  headId: string | null;
  messages: StoredSubagentMessage[];
};

export function isTerminalStatus(status: SubagentStatus): boolean {
  return SUBAGENT_TERMINAL_STATUSES.includes(status);
}
