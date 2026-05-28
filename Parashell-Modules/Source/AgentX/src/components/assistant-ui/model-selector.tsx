"use client";

import { useState, useEffect, useRef, useCallback } from "react";
import { ChevronDownIcon } from "lucide-react";

interface ModelSelectorProps {
  selectedModel: string;
  onModelChange: (model: string) => void;
}

export function ModelSelector({
  selectedModel,
  onModelChange,
}: ModelSelectorProps) {
  const [models, setModels] = useState<string[]>([]);
  const [isOpen, setIsOpen] = useState(false);
  const [isLoading, setIsLoading] = useState(true);
  const dropdownRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let cancelled = false;
    setIsLoading(true);
    fetch("/api/models")
      .then((res) => res.json())
      .then((data: { models: string[] }) => {
        if (cancelled) return;
        setModels(data.models ?? []);
        if (
          data.models &&
          data.models.length > 0 &&
          !data.models.includes(selectedModel)
        ) {
          onModelChange(data.models[0]);
        }
      })
      .catch(() => {
        if (!cancelled) setModels([]);
      })
      .finally(() => {
        if (!cancelled) setIsLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    function handleClickOutside(e: MouseEvent) {
      if (
        dropdownRef.current &&
        !dropdownRef.current.contains(e.target as Node)
      ) {
        setIsOpen(false);
      }
    }
    if (isOpen) {
      document.addEventListener("mousedown", handleClickOutside);
    }
    return () => {
      document.removeEventListener("mousedown", handleClickOutside);
    };
  }, [isOpen]);

  const handleSelect = useCallback(
    (model: string) => {
      onModelChange(model);
      setIsOpen(false);
    },
    [onModelChange],
  );

  const displayName =
    selectedModel.length > 24
      ? selectedModel.slice(0, 22) + "…"
      : selectedModel;

  return (
    <div ref={dropdownRef} className="relative">
      <button
        type="button"
        onClick={() => setIsOpen((prev) => !prev)}
        disabled={isLoading || models.length === 0}
        className="flex items-center gap-1 rounded-lg px-2 py-1 text-xs text-muted-foreground transition-colors hover:bg-muted hover:text-foreground disabled:opacity-50"
        aria-label="Select model"
        aria-expanded={isOpen}
        aria-haspopup="listbox"
      >
        <span className="max-w-[160px] truncate">
          {isLoading ? "Loading…" : displayName || "No models"}
        </span>
        <ChevronDownIcon className="size-3" />
      </button>

      {isOpen && models.length > 0 && (
        <div
          role="listbox"
          aria-label="Available models"
          className="absolute bottom-full left-0 z-50 mb-1 max-h-60 min-w-[200px] overflow-y-auto rounded-lg border border-border bg-popover p-1 shadow-lg"
        >
          {models.map((model) => (
            <button
              key={model}
              role="option"
              aria-selected={model === selectedModel}
              onClick={() => handleSelect(model)}
              className={`flex w-full items-center rounded-md px-3 py-1.5 text-left text-xs transition-colors ${
                model === selectedModel
                  ? "bg-accent font-medium text-accent-foreground"
                  : "text-popover-foreground hover:bg-muted"
              }`}
            >
              {model}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
