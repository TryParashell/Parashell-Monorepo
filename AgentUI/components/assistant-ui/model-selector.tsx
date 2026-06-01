"use client"

import * as React from "react"
import { Select as SelectPrimitive } from "radix-ui"
import { Cube } from "@phosphor-icons/react/dist/csr/Cube"
import { Brain } from "@phosphor-icons/react/dist/csr/Brain"
import { Check } from "@phosphor-icons/react/dist/csr/Check"
import { CurrencyDollar } from "@phosphor-icons/react/dist/csr/CurrencyDollar"
import { CircleNotch } from "@phosphor-icons/react/dist/csr/CircleNotch"
import { Warning } from "@phosphor-icons/react/dist/csr/Warning"

import {
  Select,
  SelectContent,
  SelectGroup,
  SelectLabel,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from "@/components/ui/tooltip"
import { cn } from "@/lib/utils"
import { useModelStore, type ModelInfo } from "@/lib/model-store"

function formatPerMillion(value: number | null | undefined): string {
  if (typeof value !== "number" || !Number.isFinite(value) || value <= 0) {
    return "?"
  }
  const decimals = value < 1 ? 3 : 2
  return `$${value.toFixed(decimals)}`
}

function getModelName(model: ModelInfo) {
  return model.friendlyName ?? model.displayName ?? model.name ?? model.id
}

function getSupportsReasoning(model: ModelInfo) {
  return model.supportsReasoning === true
}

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

  return (
    <TooltipProvider delayDuration={200}>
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
              <SelectPrimitive.Item
                key={model.id}
                value={model.id}
                className={cn(
                  "relative flex w-full cursor-default items-center gap-1.5 rounded-sm py-1.5 pr-2 pl-2 text-xs outline-hidden select-none",
                  "focus:bg-accent focus:text-accent-foreground data-[disabled]:pointer-events-none data-[disabled]:opacity-50",
                  "[&_svg]:pointer-events-none [&_svg]:shrink-0"
                )}
              >
                <span className="flex min-w-0 flex-1 items-center gap-1.5">
                  <SelectPrimitive.ItemText asChild>
                    <span className="min-w-0 truncate">
                      {getModelName(model)}
                    </span>
                  </SelectPrimitive.ItemText>
                  {getSupportsReasoning(model) ? (
                    <Tooltip>
                      <TooltipTrigger asChild>
                        <span
                          className="flex size-4 shrink-0 items-center justify-center text-muted-foreground transition-colors hover:text-foreground [&_svg]:pointer-events-auto"
                          aria-label="Reasoning"
                        >
                          <Brain className="size-3.5" weight="duotone" />
                        </span>
                      </TooltipTrigger>
                      <TooltipContent side="top">Reasoning</TooltipContent>
                    </Tooltip>
                  ) : null}
                </span>
                <span className="flex size-3.5 items-center justify-center">
                  <SelectPrimitive.ItemIndicator>
                    <Check className="size-3.5" weight="bold" />
                  </SelectPrimitive.ItemIndicator>
                </span>
                <Tooltip>
                  <TooltipTrigger asChild>
                    <span
                      className="flex size-4 items-center justify-center text-muted-foreground transition-colors hover:text-foreground [&_svg]:pointer-events-auto"
                      aria-label="Pricing"
                      onPointerDown={(event) => event.stopPropagation()}
                      onPointerUp={(event) => event.stopPropagation()}
                      onClick={(event) => {
                        event.preventDefault()
                        event.stopPropagation()
                      }}
                    >
                      <CurrencyDollar className="size-3.5" weight="duotone" />
                    </span>
                  </TooltipTrigger>
                  <TooltipContent side="right">
                    <span className="font-semibold">Per 1m:</span>{" "}
                    {formatPerMillion(model.inputCostPerMillion)}/
                    {formatPerMillion(model.outputCostPerMillion)}
                  </TooltipContent>
                </Tooltip>
              </SelectPrimitive.Item>
            ))}
          </SelectGroup>
        </SelectContent>
      </Select>
    </TooltipProvider>
  )
}
