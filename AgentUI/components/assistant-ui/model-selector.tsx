"use client"

import * as React from "react"
import { Cube } from "@phosphor-icons/react/dist/csr/Cube"
import { Brain } from "@phosphor-icons/react/dist/csr/Brain"
import { CircleNotch } from "@phosphor-icons/react/dist/csr/CircleNotch"
import { Warning } from "@phosphor-icons/react/dist/csr/Warning"

import {
  Select,
  SelectContent,
  SelectGroup,
  SelectItem,
  SelectLabel,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { cn } from "@/lib/utils"
import { useModelStore } from "@/lib/model-store"

export function ModelSelector({ className }: { className?: string }) {
  const models = useModelStore((s) => s.models)
  const selectedModel = useModelStore((s) => s.selectedModel)
  const status = useModelStore((s) => s.status)
  const error = useModelStore((s) => s.error)
  const setSelectedModel = useModelStore((s) => s.setSelectedModel)
  const loadModels = useModelStore((s) => s.loadModels)

  React.useEffect(() => {
    loadModels()
  }, [loadModels])

  const isLoading = status === "loading" || status === "idle"
  const isError = status === "error"
  const selected = models.find((model) => model.id === selectedModel)

  const getModelName = (model: {
    id: string
    friendlyName?: string
    displayName?: string
    name?: string
  }) => model.friendlyName ?? model.displayName ?? model.name ?? model.id

  const getSupportsReasoning = (model: {
    supportsReasoning?: boolean
  }) => model.supportsReasoning === true

  return (
    <Select
      value={selectedModel ?? undefined}
      onValueChange={setSelectedModel}
      disabled={isLoading || isError || models.length === 0}
    >
      <SelectTrigger
        size="sm"
        className={cn(
          "h-8 max-w-[200px] gap-1.5 rounded-md border-0 bg-transparent px-2 text-xs text-muted-foreground shadow-none hover:bg-accent hover:text-foreground focus-visible:ring-0 data-[state=open]:bg-accent dark:bg-transparent dark:hover:bg-accent",
          className
        )}
        aria-label="Select model"
      >
        {isLoading ? (
          <CircleNotch className="size-3.5 animate-spin" />
        ) : isError ? (
          <Warning className="size-3.5 text-[var(--ps-warning)]" />
        ) : (
          <Cube className="size-3.5" weight="duotone" />
        )}
        {selected ? (
          <span className="flex min-w-0 items-center gap-1.5">
            <span className="truncate">{getModelName(selected)}</span>
            {getSupportsReasoning(selected) ? (
              <Brain className="size-3.5 shrink-0" weight="duotone" />
            ) : null}
          </span>
        ) : (
          <SelectValue
            placeholder={
              isLoading
                ? "Loading models…"
                : isError
                  ? "Models unavailable"
                  : "Select a model"
            }
          />
        )}
      </SelectTrigger>
      <SelectContent position="popper" align="start" className="max-h-72">
        <SelectGroup>
          {isError ? (
            <SelectLabel>{error ?? "Failed to load models"}</SelectLabel>
          ) : null}
          {models.map((model) => (
            <SelectItem key={model.id} value={model.id} className="text-xs">
              <span className="flex min-w-0 items-center gap-1.5">
                <span className="truncate">{getModelName(model)}</span>
                {getSupportsReasoning(model) ? (
                  <Brain className="size-3.5 shrink-0 text-muted-foreground" weight="duotone" />
                ) : null}
              </span>
            </SelectItem>
          ))}
        </SelectGroup>
      </SelectContent>
    </Select>
  )
}
