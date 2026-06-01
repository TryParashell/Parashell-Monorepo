"use client"

import * as React from "react"
import Image from "next/image"
import { Select as SelectPrimitive } from "radix-ui"
import { Cube } from "@phosphor-icons/react/dist/csr/Cube"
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
  Popover,
  PopoverContent,
  PopoverTrigger,
} from "@/components/ui/popover"
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from "@/components/ui/tooltip"
import { cn } from "@/lib/utils"
import {
  useModelStore,
  getModelEffortOptions,
  resolveReasoningEffort,
  type ModelInfo,
  type ReasoningEffortChoice,
} from "@/lib/model-store"

const EFFORT_META: Record<ReasoningEffortChoice, { label: string }> = {
  off: { label: "Off" },
  minimal: { label: "Minimal" },
  low: { label: "Low" },
  medium: { label: "Medium" },
  high: { label: "High" },
  xhigh: { label: "X-High" },
}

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

function splitModelName(model: ModelInfo): {
  company: string | null
  label: string
} {
  const full = getModelName(model)
  const colon = full.indexOf(":")
  if (colon > 0) {
    const company = full.slice(0, colon).trim()
    const label = full.slice(colon + 1).trim()
    if (company && label) return { company, label }
  }
  return { company: model.ownedBy ?? null, label: full }
}

function CompanyLogo({
  company,
  className,
}: {
  company: string
  className?: string
}) {
  const src = `/api/logo?company=${encodeURIComponent(company)}&size=48`
  return (
    <Image
      src={src}
      alt=""
      aria-hidden
      width={16}
      height={16}
      unoptimized
      className={cn("size-3 shrink-0 object-contain opacity-90", className)}
    />
  )
}

function EffortBadge({
  effort,
  className,
}: {
  effort: ReasoningEffortChoice
  className?: string
}) {
  const meta = EFFORT_META[effort]
  return (
    <span
      aria-hidden
      className={cn(
        "text-[10px] leading-none text-white opacity-50",
        className
      )}
    >
      {meta.label}
    </span>
  )
}

function ReasoningEffortControl({ modelId }: { modelId: string }) {
  const [open, setOpen] = React.useState(false)
  const model = useModelStore((s) => s.models.find((m) => m.id === modelId))
  const storedEffort = useModelStore((s) => s.reasoningEfforts[modelId])
  const setReasoningEffort = useModelStore((s) => s.setReasoningEffort)

  const options = React.useMemo(
    () => getModelEffortOptions(model),
    [model]
  )
  const effort = React.useMemo(
    () => resolveReasoningEffort(model, storedEffort),
    [model, storedEffort]
  )

  if (options.length === 0) return null

  return (
    <Popover open={open} onOpenChange={setOpen} modal={false}>
      <PopoverTrigger asChild>
        <span
          role="button"
          tabIndex={-1}
          aria-label={`Reasoning effort: ${EFFORT_META[effort].label}`}
          className="flex size-4 items-center justify-center text-muted-foreground transition-colors hover:text-foreground [&_svg]:pointer-events-auto"
          onPointerDown={(event) => event.stopPropagation()}
          onPointerUp={(event) => event.stopPropagation()}
          onKeyDown={(event) => event.stopPropagation()}
          onClick={(event) => event.stopPropagation()}
        >
          <Image
            src="/brainiac.svg"
            alt=""
            aria-hidden
            width={14}
            height={14}
            className="size-3.5 opacity-65"
          />
        </span>
      </PopoverTrigger>
      <PopoverContent
        side="right"
        align="center"
        sideOffset={8}
        data-reasoning-effort-popover=""
        onOpenAutoFocus={(event) => event.preventDefault()}
        onCloseAutoFocus={(event) => event.preventDefault()}
        onFocusOutside={(event) => event.preventDefault()}
        onInteractOutside={(event) => {
          const target = event.target as Element | null
          if (target?.closest("[data-slot=select-content]")) {
            event.preventDefault()
          }
        }}
        className="pointer-events-auto flex w-auto min-w-32 flex-col gap-0.5 p-1"
      >
        <span className="px-2 py-1 text-[11px] font-medium text-muted-foreground">
          Reasoning effort
        </span>
        {options.map((option) => {
          const meta = EFFORT_META[option]
          const active = option === effort
          return (
            <button
              key={option}
              type="button"
              onPointerDown={(event) => {
                event.preventDefault()
                event.stopPropagation()
                setReasoningEffort(modelId, option)
                setOpen(false)
              }}
              className={cn(
                "flex cursor-pointer items-center rounded-sm px-2 py-1.5 text-xs outline-none transition-colors",
                active
                  ? "bg-accent text-accent-foreground"
                  : "text-foreground hover:bg-accent/60"
              )}
            >
              <span>{meta.label}</span>
            </button>
          )
        })}
      </PopoverContent>
    </Popover>
  )
}

export function ModelSelector({ className }: { className?: string }) {
  const models = useModelStore((s) => s.models)
  const selectedModel = useModelStore((s) => s.selectedModel)
  const reasoningEfforts = useModelStore((s) => s.reasoningEfforts)
  const getReasoningEffort = useModelStore((s) => s.getReasoningEffort)
  const getEffortOptions = useModelStore((s) => s.getEffortOptions)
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
  const selectedInfo = selected ? splitModelName(selected) : null
  const selectedStoredEffort = selected
    ? reasoningEfforts[selected.id]
    : undefined
  const selectedEffort: ReasoningEffortChoice = selected
    ? resolveReasoningEffort(selected, selectedStoredEffort)
    : "medium"
  const selectedHasEffortOptions = selected
    ? getModelEffortOptions(selected).length > 0
    : false

  return (
    <TooltipProvider delayDuration={200}>
      <Select
        value={selectedModel ?? ""}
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
          ) : selectedInfo?.company ? (
            <CompanyLogo
              company={selectedInfo.company}
              className="opacity-100"
            />
          ) : (
            <Cube className="size-3.5" weight="duotone" />
          )}
          {selected && selectedInfo ? (
            <span className="flex min-w-0 items-center gap-1.5">
              <span className="truncate opacity-90">{selectedInfo.label}</span>
              {selectedHasEffortOptions ? (
                <EffortBadge effort={selectedEffort} className="shrink-0" />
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
        <SelectContent
          position="popper"
          align="start"
          className="max-h-72"
          onPointerDownOutside={(event) => {
            const target = event.target as Element | null
            if (target?.closest("[data-reasoning-effort-popover]")) {
              event.preventDefault()
            }
          }}
        >
          <SelectGroup>
            {isError ? (
              <SelectLabel>{error ?? "Failed to load models"}</SelectLabel>
            ) : null}
            {models.map((model) => {
              const { company, label } = splitModelName(model)
              return (
                <SelectPrimitive.Item
                  key={model.id}
                  value={model.id}
                  className={cn(
                    "relative flex w-full cursor-default items-center gap-1.5 rounded-sm py-1.5 pr-2 pl-2 text-xs outline-hidden select-none",
                    "focus:bg-accent focus:text-accent-foreground data-[disabled]:pointer-events-none data-[disabled]:opacity-50",
                    "data-[state=checked]:bg-accent data-[state=checked]:text-accent-foreground",
                    "[&_svg]:pointer-events-none [&_svg]:shrink-0"
                  )}
                >
                  {company ? (
                    <CompanyLogo company={company} />
                  ) : (
                    <Cube className="size-4 text-muted-foreground" weight="duotone" />
                  )}
                  <span className="flex min-w-0 flex-1 items-center gap-1.5">
                    <SelectPrimitive.ItemText asChild>
                      <span className="min-w-0 truncate">{label}</span>
                    </SelectPrimitive.ItemText>
                    <Tooltip>
                      <TooltipTrigger asChild>
                        <span
                          className="flex size-4 shrink-0 items-center justify-center text-muted-foreground transition-colors hover:text-foreground [&_svg]:pointer-events-auto"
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
                      <TooltipContent side="top">
                        <span className="font-semibold">Per 1m:</span>{" "}
                        {formatPerMillion(model.inputCostPerMillion)}/
                        {formatPerMillion(model.outputCostPerMillion)}
                      </TooltipContent>
                    </Tooltip>
                  </span>
                  <ReasoningEffortControl modelId={model.id} />
                </SelectPrimitive.Item>
              )
            })}
          </SelectGroup>
        </SelectContent>
      </Select>
    </TooltipProvider>
  )
}
