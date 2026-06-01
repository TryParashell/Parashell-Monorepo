import { create } from "zustand"

export type ModelInfo = {
  id: string
  ownedBy?: string
  created?: number
  friendlyName?: string
  displayName?: string
  name?: string
  supportsReasoning?: boolean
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

type ModelStatus = "idle" | "loading" | "ready" | "error"

type ModelStore = {
  models: ModelInfo[]
  selectedModel: string | null
  status: ModelStatus
  error: string | null
  setSelectedModel: (id: string) => void
  loadModels: () => Promise<void>
}

const STORAGE_KEY = "agentui:selected-model"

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

function normalizeModel(model: ModelInfo): ModelInfo {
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
    supportsReasoning: model.supportsReasoning === true,
    contextLength: model.contextLength,
    maxOutputTokens: model.maxOutputTokens,
    inputCostPerMillion: model.inputCostPerMillion ?? null,
    outputCostPerMillion: model.outputCostPerMillion ?? null,
  }
}

export const useModelStore = create<ModelStore>((set, get) => ({
  models: [],
  selectedModel: null,
  status: "idle",
  error: null,

  setSelectedModel: (id: string) => {
    persistModel(id)
    set({ selectedModel: id })
  },

  loadModels: async () => {
    if (get().status === "loading") return
    set({ status: "loading", error: null })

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
          : (models[0]?.id ?? null)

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