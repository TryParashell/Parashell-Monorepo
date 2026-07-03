"use client";

import type { CSSProperties } from "react";
import { cn } from "@/lib/utils";

const SHIMMER_STYLE = {
  color: "#BF364C",
  "--shimmer-color": "#6647B4",
} as CSSProperties;

type StatusTextProps = {
  children: string;
  shimmer?: boolean;
  className?: string;
};

export function StatusText({
  children,
  shimmer = false,
  className,
}: StatusTextProps) {
  if (shimmer) {
    return (
      <span
        className={`shimmer text-xs${className ? ` ${className}` : ""}`}
        style={SHIMMER_STYLE}
      >
        {children}
      </span>
    );
  }

  return (
    <span className={cn("text-xs text-foreground/40", className)}>
      {children}
    </span>
  );
}
