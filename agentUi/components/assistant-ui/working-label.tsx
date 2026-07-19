"use client";

import { useEffect, useState } from "react";
import { cn } from "@/lib/utils";

const DOT_INTERVAL_MS = 400;
const DOT_SLOTS = [0, 1, 2] as const;

type WorkingLabelProps = {
  active?: boolean;
  className?: string;
};

export function WorkingLabel({ active = false, className }: WorkingLabelProps) {
  const [step, setStep] = useState(0);

  useEffect(() => {
    if (!active) return;
    setStep(0);
    const id = setInterval(() => {
      setStep((prev) => (prev + 1) % DOT_SLOTS.length);
    }, DOT_INTERVAL_MS);
    return () => clearInterval(id);
  }, [active]);

  const visibleDots = active ? step + 1 : DOT_SLOTS.length;

  return (
    <span
      aria-label="Working"
      className={cn(
        "text-xs text-foreground/40",
        active && "shimmer",
        className,
      )}
    >
      Working
      <span aria-hidden className="inline-flex">
        {DOT_SLOTS.map((slot) => (
          <span
            key={slot}
            className={slot < visibleDots ? undefined : "opacity-0"}
          >
            .
          </span>
        ))}
      </span>
    </span>
  );
}
