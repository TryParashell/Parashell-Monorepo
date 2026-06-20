"use client";

import * as React from "react";
import type { Icon } from "@phosphor-icons/react";

import { getResolvedPhosphorIcon, loadPhosphorRegistry } from "./phosphor-icon";

export function usePhosphorIcon(name: string): Icon | null {
  const [, setVersion] = React.useState(0);
  const resolved = getResolvedPhosphorIcon(name);

  React.useEffect(() => {
    if (resolved) return;
    let active = true;
    const rerender = () => {
      if (active) setVersion((version) => version + 1);
    };
    loadPhosphorRegistry().then(rerender, rerender);
    return () => {
      active = false;
    };
  }, [name, resolved]);

  return resolved;
}
