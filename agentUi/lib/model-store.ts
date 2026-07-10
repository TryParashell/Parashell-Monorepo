import { create } from "zustand";

import { useAuthStore } from "@/lib/auth/auth-store";

export type ModelInfo = {
  id: string;
  ownedBy?: string;
  created?: number;
  friendlyName?: string;
  displayName?: string;
  name?: string;
  supportsReasoning?: boolean;
  reasoningEffortLevels?: ReasoningEffort[];
  reasoningCanDisable?: boolean;
  contextLength?: number;
  maxOutputTokens?: number;
  inputCostPerMillion?: number | null;
  outputCostPerMillion?: number | null;
};

type ModelsApiResponse = {
  models?: ModelInfo[];
  defaultModel?: string | null;
  error?: string;
  detail?: string;
};

export type ReasoningEffort =
  "minimal" | "low" | "medium" | "high" | "xhigh" | "max";

export type ReasoningEffortChoice = ReasoningEffort | "off";

export const REASONING_EFFORT_ORDER: readonly ReasoningEffort[] = [
  "minimal",
  "low",
  "medium",
  "high",
  "xhigh",
  "max",
];

function isReasoningEffort(value: unknown): value is ReasoningEffort {
  return (
    value === "minimal" ||
    value === "low" ||
    value === "medium" ||
    value === "high" ||
    value === "xhigh" ||
    value === "max"
  );
}

function isReasoningEffortChoice(
  value: unknown,
): value is ReasoningEffortChoice {
  return value === "off" || isReasoningEffort(value);
}

type ModelStatus = "idle" | "loading" | "ready" | "error";

type ModelStore = {
  models: ModelInfo[];
  selectedModel: string | null;
  reasoningEfforts: Record<string, ReasoningEffortChoice>;
  status: ModelStatus;
  error: string | null;
  setSelectedModel: (id: string) => void;
  setReasoningEffort: (id: string, effort: ReasoningEffortChoice) => void;
  getReasoningEffort: (id: string | null) => ReasoningEffortChoice;
  getEffortOptions: (id: string | null) => ReasoningEffortChoice[];
  loadModels: () => Promise<void>;
};

const DEFAULT_EFFORT: ReasoningEffort = "medium";
const SELECTED_MODEL_STORAGE_KEY = "agentui:selected-model";
const REASONING_EFFORTS_STORAGE_KEY = "agentui:reasoning-efforts";

function canUseLocalStorage() {
  return (
    typeof window !== "undefined" && typeof window.localStorage !== "undefined"
  );
}

function readStoredSelectedModel(): string | null {
  if (!canUseLocalStorage()) return null;
  try {
    const stored = window.localStorage.getItem(SELECTED_MODEL_STORAGE_KEY);
    return stored && stored.trim().length > 0 ? stored : null;
  } catch {
    return null;
  }
}

function writeStoredSelectedModel(id: string | null) {
  if (!canUseLocalStorage()) return;
  try {
    if (id) {
      window.localStorage.setItem(SELECTED_MODEL_STORAGE_KEY, id);
    } else {
      window.localStorage.removeItem(SELECTED_MODEL_STORAGE_KEY);
    }
  } catch {
    // Ignore storage failures, such as private browsing quota restrictions.
  }
}

function readStoredReasoningEfforts(): Record<string, ReasoningEffortChoice> {
  if (!canUseLocalStorage()) return {};
  try {
    const stored = window.localStorage.getItem(REASONING_EFFORTS_STORAGE_KEY);
    if (!stored) return {};
    const parsed = JSON.parse(stored) as unknown;
    if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
      return {};
    }
    return Object.entries(parsed).reduce<Record<string, ReasoningEffortChoice>>(
      (acc, [modelId, effort]) => {
        if (modelId && isReasoningEffortChoice(effort)) {
          acc[modelId] = effort;
        }
        return acc;
      },
      {},
    );
  } catch {
    return {};
  }
}

function writeStoredReasoningEfforts(
  efforts: Record<string, ReasoningEffortChoice>,
) {
  if (!canUseLocalStorage()) return;
  try {
    window.localStorage.setItem(
      REASONING_EFFORTS_STORAGE_KEY,
      JSON.stringify(efforts),
    );
  } catch {
    // Ignore storage failures, such as private browsing quota restrictions.
  }
}

export function getModelEffortOptions(
  model: ModelInfo | undefined,
): ReasoningEffortChoice[] {
  if (!model || model.supportsReasoning !== true) return [];
  const levels =
    model.reasoningEffortLevels && model.reasoningEffortLevels.length > 0
      ? REASONING_EFFORT_ORDER.filter((tier) =>
          model.reasoningEffortLevels!.includes(tier),
        )
      : [];
  const options: ReasoningEffortChoice[] = [...levels];
  if (model.reasoningCanDisable) {
    options.push("off");
  }
  return options;
}

function pickDefaultEffort(
  options: ReasoningEffortChoice[],
): ReasoningEffortChoice {
  if (options.length === 0) return DEFAULT_EFFORT;
  if (options.includes(DEFAULT_EFFORT)) return DEFAULT_EFFORT;
  const firstTier = options.find((option) => option !== "off");
  return firstTier ?? options[0];
}

export function resolveReasoningEffort(
  model: ModelInfo | undefined,
  stored: ReasoningEffortChoice | undefined,
): ReasoningEffortChoice {
  const options = getModelEffortOptions(model);
  if (options.length === 0) {
    return stored && isReasoningEffortChoice(stored) ? stored : DEFAULT_EFFORT;
  }
  if (stored && options.includes(stored)) {
    return stored;
  }
  return pickDefaultEffort(options);
}

function normalizeModel(model: ModelInfo): ModelInfo {
  const supportsReasoning = model.supportsReasoning === true;
  const providedEffortLevels = new Set(model.reasoningEffortLevels ?? []);
  const reasoningEffortLevels = supportsReasoning
    ? REASONING_EFFORT_ORDER.filter((tier) => providedEffortLevels.has(tier))
    : [];

  return {
    id: model.id,
    ownedBy: model.ownedBy,
    created: model.created,
    friendlyName:
      model.friendlyName ?? model.displayName ?? model.name ?? model.id,
    displayName: model.displayName,
    name: model.name,
    supportsReasoning,
    reasoningEffortLevels,
    reasoningCanDisable:
      supportsReasoning && model.reasoningCanDisable === true,
    contextLength: model.contextLength,
    maxOutputTokens: model.maxOutputTokens,
    inputCostPerMillion: model.inputCostPerMillion ?? null,
    outputCostPerMillion: model.outputCostPerMillion ?? null,
  };
}

function pickCheapestMediumReasoningModel(models: ModelInfo[]): string | null {
  const candidates = models.filter((m) => {
    if (!m.supportsReasoning) return false;
    return getModelEffortOptions(m).includes("medium");
  });
  if (candidates.length === 0) return null;
  candidates.sort((a, b) => {
    const aCost =
      typeof a.outputCostPerMillion === "number" && a.outputCostPerMillion > 0
        ? a.outputCostPerMillion
        : Infinity;
    const bCost =
      typeof b.outputCostPerMillion === "number" && b.outputCostPerMillion > 0
        ? b.outputCostPerMillion
        : Infinity;
    return aCost - bCost;
  });
  return candidates[0].id;
}

export const useModelStore = create<ModelStore>((set, get) => ({
  models: [],
  selectedModel: readStoredSelectedModel(),
  reasoningEfforts: readStoredReasoningEfforts(),
  status: "idle",
  error: null,

  setSelectedModel: (id: string) => {
    writeStoredSelectedModel(id);
    set({ selectedModel: id });
  },

  setReasoningEffort: (id: string, effort: ReasoningEffortChoice) => {
    const model = get().models.find((m) => m.id === id);
    const options = getModelEffortOptions(model);
    if (options.length > 0 && !options.includes(effort)) return;
    const nextEfforts = { ...get().reasoningEfforts, [id]: effort };
    writeStoredReasoningEfforts(nextEfforts);
    set({ reasoningEfforts: nextEfforts });
  },

  getReasoningEffort: (id: string | null) => {
    if (!id) return DEFAULT_EFFORT;
    const model = get().models.find((m) => m.id === id);
    return resolveReasoningEffort(model, get().reasoningEfforts[id]);
  },

  getEffortOptions: (id: string | null) => {
    if (!id) return [];
    const model = get().models.find((m) => m.id === id);
    return getModelEffortOptions(model);
  },

  loadModels: async () => {
    const current = get().status;
    if (current === "loading" || current === "ready") return;
    set({ status: "loading", error: null });

    try {
      const token = useAuthStore.getState().getAccessToken();
      const headers: Record<string, string> = {};
      if (token) {
        headers.Authorization = `Bearer ${token}`;
      }
      const res = await fetch("/api/models", { cache: "no-store", headers });
      const body = (await res.json()) as ModelsApiResponse;

      if (!res.ok || body.error) {
        set({
          status: "error",
          error: body.error ?? `Request failed with status ${res.status}`,
        });
        return;
      }

      const models = (body.models ?? []).reduce<ModelInfo[]>((acc, m) => {
        if (typeof m.id === "string" && m.id.length > 0) {
          acc.push(normalizeModel(m));
        }
        return acc;
      }, []);

      const manualSelection = get().selectedModel;
      const hasManual =
        !!manualSelection && models.some((m) => m.id === manualSelection);

      const nextSelected = hasManual
        ? manualSelection
        : (pickCheapestMediumReasoningModel(models) ?? models[0]?.id ?? null);

      writeStoredSelectedModel(nextSelected);

      set({
        models,
        selectedModel: nextSelected,
        status: "ready",
        error: null,
      });
    } catch (err) {
      set({
        status: "error",
        error: err instanceof Error ? err.message : String(err),
      });
    }
  },
}));
