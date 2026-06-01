import { create } from "zustand"

export type ModelInfo = {
  id: string
  ownedBy?: string
  created?: number
  friendlyName?: string
  displayName?: string
  name?: string
  supportsReasoning?: boolean
  reasoningEffortLevels?: ReasoningEffort[]
  reasoningCanDisable?: boolean
  contextLength?: number
  maxOutputTokens?: number
  inputCostPerMillion?: number | null
  outputCostPerMillion?: number | null
}

type ModelsApiResponse = {
  models?: ModelInfo[]
  defaultModel?: string | null
  error?: string
  detail?: string
}

export type ReasoningEffort =
  | "minimal"
  | "low"
  | "medium"
  | "high"
  | "xhigh"

export type ReasoningEffortChoice = ReasoningEffort | "off"

export const REASONING_EFFORT_ORDER: readonly ReasoningEffort[] = [
  "minimal",
  "low",
  "medium",
  "high",
  "xhigh",
]

function isReasoningEffort(value: unknown): value is ReasoningEffort {
  return (
    value === "minimal" ||
    value === "low" ||
    value === "medium" ||
    value === "high" ||
    value === "xhigh"
  )
}

function isReasoningEffortChoice(value: unknown): value is ReasoningEffortChoice {
  return value === "off" || isReasoningEffort(value)
}

type ModelStatus = "idle" | "loading" | "ready" | "error"

type ModelStore = {
  models: ModelInfo[]
  selectedModel: string | null
  reasoningEfforts: Record<string, ReasoningEffortChoice>
  status: ModelStatus
  error: string | null
  setSelectedModel: (id: string) => void
  setReasoningEffort: (id: string, effort: ReasoningEffortChoice) => void
  getReasoningEffort: (id: string | null) => ReasoningEffortChoice
  getEffortOptions: (id: string | null) => ReasoningEffortChoice[]
  loadModels: () => Promise<void>
}

const STORAGE_KEY = "agentui:selected-model"
const EFFORT_STORAGE_KEY = "agentui:reasoning-efforts"
const DEFAULT_EFFORT: ReasoningEffort = "medium"

export function getModelEffortOptions(
  model: ModelInfo | undefined
): ReasoningEffortChoice[] {
  if (!model || model.supportsReasoning !== true) return []
  const levels =
    model.reasoningEffortLevels && model.reasoningEffortLevels.length > 0
      ? REASONING_EFFORT_ORDER.filter((tier) =>
          model.reasoningEffortLevels!.includes(tier)
        )
      : []
  const options: ReasoningEffortChoice[] = [...levels]
  if (model.reasoningCanDisable) {
    options.push("off")
  }
  return options
}

function pickDefaultEffort(
  options: ReasoningEffortChoice[]
): ReasoningEffortChoice {
  if (options.length === 0) return DEFAULT_EFFORT
  if (options.includes(DEFAULT_EFFORT)) return DEFAULT_EFFORT
  const firstTier = options.find((option) => option !== "off")
  return firstTier ?? options[0]
}

export function resolveReasoningEffort(
  model: ModelInfo | undefined,
  stored: ReasoningEffortChoice | undefined
): ReasoningEffortChoice {
  const options = getModelEffortOptions(model)

  if (options.length === 0) {
    return stored && isReasoningEffortChoice(stored) ? stored : DEFAULT_EFFORT
  }

  if (stored && options.includes(stored)) {
    return stored
  }

  return pickDefaultEffort(options)
}

function readStoredModel(): string | null {
  if (typeof window === "undefined") return null
  try {
    return window.localStorage.getItem(STORAGE_KEY)
  } catch {
    return null
  }
}

function persistModel(id: string) {
  if (typeof window === "undefined") return
  try {
    window.localStorage.setItem(STORAGE_KEY, id)
  } catch {
    return
  }
}

function readStoredEfforts(): Record<string, ReasoningEffortChoice> {
  if (typeof window === "undefined") return {}
  try {
    const raw = window.localStorage.getItem(EFFORT_STORAGE_KEY)
    if (!raw) return {}
    const parsed = JSON.parse(raw) as Record<string, unknown>
    const result: Record<string, ReasoningEffortChoice> = {}
    for (const [key, value] of Object.entries(parsed)) {
      if (isReasoningEffortChoice(value)) {
        result[key] = value
      }
    }
    return result
  } catch {
    return {}
  }
}

function persistEfforts(efforts: Record<string, ReasoningEffortChoice>) {
  if (typeof window === "undefined") return
  try {
    window.localStorage.setItem(EFFORT_STORAGE_KEY, JSON.stringify(efforts))
  } catch {
    return
  }
}

function normalizeModel(model: ModelInfo): ModelInfo {
  const supportsReasoning = model.supportsReasoning === true
  const reasoningEffortLevels = supportsReasoning
    ? REASONING_EFFORT_ORDER.filter((tier) =>
        (model.reasoningEffortLevels ?? []).includes(tier)
      )
    : []

  return {
    id: model.id,
    ownedBy: model.ownedBy,
    created: model.created,
    friendlyName:
      model.friendlyName ??
      model.displayName ??
      model.name ??
      model.id,
    displayName: model.displayName,
    name: model.name,
    supportsReasoning,
    reasoningEffortLevels,
    reasoningCanDisable: supportsReasoning && model.reasoningCanDisable === true,
    contextLength: model.contextLength,
    maxOutputTokens: model.maxOutputTokens,
    inputCostPerMillion: model.inputCostPerMillion ?? null,
    outputCostPerMillion: model.outputCostPerMillion ?? null,
  }
}

function pickCheapestMediumReasoningModel(models: ModelInfo[]): string | null {
  const candidates = models.filter((m) => {
    if (!m.supportsReasoning) return false
    const options = getModelEffortOptions(m)
    return options.includes("medium")
  })

  if (candidates.length === 0) return null

  candidates.sort((a, b) => {
    const aCost = typeof a.outputCostPerMillion === "number" && a.outputCostPerMillion > 0
      ? a.outputCostPerMillion
      : Infinity
    const bCost = typeof b.outputCostPerMillion === "number" && b.outputCostPerMillion > 0
      ? b.outputCostPerMillion
      : Infinity
    return aCost - bCost
  })

  return candidates[0].id
}

export const useModelStore = create<ModelStore>((set, get) => ({
  models: [],
  selectedModel: null,
  reasoningEfforts: {},
  status: "idle",
  error: null,

  setSelectedModel: (id: string) => {
    persistModel(id)
    set({ selectedModel: id })
  },

  setReasoningEffort: (id: string, effort: ReasoningEffortChoice) => {
    const model = get().models.find((m) => m.id === id)
    const options = getModelEffortOptions(model)
    if (options.length > 0 && !options.includes(effort)) {
      return
    }
    const next = { ...get().reasoningEfforts, [id]: effort }
    persistEfforts(next)
    set({ reasoningEfforts: next })
  },

  getReasoningEffort: (id: string | null) => {
    if (!id) return DEFAULT_EFFORT
    const model = get().models.find((m) => m.id === id)
    return resolveReasoningEffort(model, get().reasoningEfforts[id])
  },

  getEffortOptions: (id: string | null) => {
    if (!id) return []
    const model = get().models.find((m) => m.id === id)
    return getModelEffortOptions(model)
  },

  loadModels: async () => {
    if (get().status === "loading") return
    set({ status: "loading", error: null, reasoningEfforts: readStoredEfforts() })

    try {
      const res = await fetch("/api/models", { cache: "no-store" })
      const body = (await res.json()) as ModelsApiResponse

      if (!res.ok || body.error) {
        set({
          status: "error",
          error: body.error ?? `Request failed with status ${res.status}`,
        })
        return
      }

      const models = (body.models ?? [])
        .filter((m) => typeof m.id === "string" && m.id.length > 0)
        .map(normalizeModel)

      const stored = get().selectedModel ?? readStoredModel()
      const hasStored = !!stored && models.some((m) => m.id === stored)
      const hasDefault =
        !!body.defaultModel && models.some((m) => m.id === body.defaultModel)

      const nextSelected = hasStored
        ? stored
        : hasDefault
          ? body.defaultModel!
          : (pickCheapestMediumReasoningModel(models) ?? models[0]?.id ?? null)

      if (nextSelected && nextSelected !== stored) {
        persistModel(nextSelected)
      }

      set({
        models,
        selectedModel: nextSelected,
        status: "ready",
        error: null,
      })
    } catch (err) {
      set({
        status: "error",
        error: err instanceof Error ? err.message : String(err),
      })
    }
  },
}))