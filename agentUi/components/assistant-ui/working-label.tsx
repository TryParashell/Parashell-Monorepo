"use client";

import { useEffect, useState } from "react";
import { cn } from "@/lib/utils";

const DOT_INTERVAL_MS = 400;
const DOT_SLOTS = [0, 1, 2] as const;

function formatWorkedFor(seconds: number): string {
  const total = Math.max(1, seconds);
  if (total < 60) {
    return `Worked for ${total} ${total === 1 ? "second" : "seconds"}`;
  }
  if (total < 3600) {
    const minutes = Math.round(total / 60);
    return `Worked for ${minutes} ${minutes === 1 ? "minute" : "minutes"}`;
  }
  const hours = Math.round(total / 3600);
  return `Worked for ${hours} ${hours === 1 ? "hour" : "hours"}`;
}

type WorkingLabelProps = {
  active?: boolean;
  activeLabel?: string;
  duration?: number;
  className?: string;
};

export function WorkingLabel({
  active = false,
  activeLabel = "Working",
  duration,
  className,
}: WorkingLabelProps) {
  const [step, setStep] = useState(0);

  useEffect(() => {
    if (!active) return;
    setStep(0);
    const id = setInterval(() => {
      setStep((prev) => (prev + 1) % DOT_SLOTS.length);
    }, DOT_INTERVAL_MS);
    return () => clearInterval(id);
  }, [active]);

  if (!active) {
    return (
      <span className={cn("text-xs text-foreground/40", className)}>
        {duration != null ? formatWorkedFor(duration) : "Worked"}
      </span>
    );
  }

  const visibleDots = step + 1;

  return (
    <span
      aria-label={activeLabel}
      className={cn("shimmer text-xs text-foreground/40", className)}
    >
      {activeLabel}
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
