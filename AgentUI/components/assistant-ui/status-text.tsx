"use client";

import type { CSSProperties } from "react";
import { TextAnimate } from "@/components/magicui/text-animate";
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
      <TextAnimate
        as="span"
        by="character"
        animation="blurInUp"
        duration={0.4}
        once
        className={cn("shimmer-container inline-block text-xs", className)}
        segmentClassName="shimmer"
        style={SHIMMER_STYLE}
      >
        {children}
      </TextAnimate>
    );
  }

  return (
    <TextAnimate
      as="span"
      by="character"
      animation="blurInUp"
      duration={0.4}
      once
      className={cn("inline-block text-xs text-foreground/40", className)}
    >
      {children}
    </TextAnimate>
  );
}
