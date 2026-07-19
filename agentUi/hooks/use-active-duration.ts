"use client";

import { useEffect, useRef, useState } from "react";

export function useActiveDuration(active: boolean): number | undefined {
  const startedAtRef = useRef<number | null>(null);
  const settledRef = useRef(false);
  const [durationSec, setDurationSec] = useState<number | undefined>(undefined);

  useEffect(() => {
    if (active) {
      startedAtRef.current ??= Date.now();
      return;
    }
    if (startedAtRef.current === null || settledRef.current) return;
    settledRef.current = true;
    setDurationSec(Math.round((Date.now() - startedAtRef.current) / 1000));
  }, [active]);

  return durationSec;
}
