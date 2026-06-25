"use client";

import * as React from "react";
import type { Icon, IconProps } from "@phosphor-icons/react";

import { getCachedPhosphorIcon, loadPhosphorIcon } from "@/lib/phosphor-icon";

type PhosphorDynamicIconProps = Omit<IconProps, "ref"> & {
  name: string;
  fallback?: Icon | null;
};

export function PhosphorDynamicIcon({
  name,
  fallback = null,
  ...iconProps
}: PhosphorDynamicIconProps) {
  const [resolved, setResolved] = React.useState<Icon | null>(() =>
    getCachedPhosphorIcon(name),
  );

  React.useEffect(() => {
    const cached = getCachedPhosphorIcon(name);
    if (cached) {
      setResolved(() => cached);
      return;
    }

    let active = true;
    setResolved(null);
    loadPhosphorIcon(name).then((icon) => {
      if (active) setResolved(() => icon);
    });

    return () => {
      active = false;
    };
  }, [name]);

  const Resolved = resolved ?? fallback;
  if (!Resolved) return null;
  return <Resolved {...iconProps} />;
}
