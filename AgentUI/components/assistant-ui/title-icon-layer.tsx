"use client";

import { ChatIcon } from "@phosphor-icons/react";

import { usePhosphorIcon } from "@/lib/use-phosphor-icon";
import { cn } from "@/lib/utils";

export function TitleIconLayer({ name, out }: { name: string; out?: boolean }) {
  const Resolved = usePhosphorIcon(name) ?? ChatIcon;
  return (
    <Resolved
      weight="duotone"
      aria-hidden
      className={cn(
        "absolute inset-0 size-4 duration-300",
        out
          ? "animate-out fade-out-0 zoom-out-50 fill-mode-forwards"
          : "animate-in fade-in-0 zoom-in-50",
      )}
    />
  );
}
