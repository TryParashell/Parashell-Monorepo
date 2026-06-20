"use client";

import { useEffect, useState } from "react";
import { GrainGradient } from "@paper-design/shaders-react";

const GRADIENT_TOKENS = ["--primary", "--chart-5", "--secondary"] as const;
const BACK_TOKEN = "--foreground";

function resolveToken(token: string): string {
  const raw = getComputedStyle(document.documentElement)
    .getPropertyValue(token)
    .trim();
  const canvas = document.createElement("canvas");
  const ctx = canvas.getContext("2d");
  if (!ctx || raw.length === 0) {
    return raw;
  }
  ctx.fillStyle = "#000000";
  ctx.fillStyle = raw;
  return ctx.fillStyle;
}

interface ResolvedPalette {
  colors: string[];
  colorBack: string;
}

function resolvePalette(): ResolvedPalette {
  return {
    colors: GRADIENT_TOKENS.map(resolveToken),
    colorBack: resolveToken(BACK_TOKEN),
  };
}

export function HeroGrainGradient() {
  const [palette, setPalette] = useState<ResolvedPalette | null>(null);

  useEffect(() => {
    const update = () => setPalette(resolvePalette());
    update();
    const observer = new MutationObserver(update);
    observer.observe(document.documentElement, {
      attributes: true,
      attributeFilter: ["class", "style"],
    });
    return () => observer.disconnect();
  }, []);

  return (
    <div className="aspect-video w-full overflow-hidden rounded-lg border border-border">
      {palette ? (
        <GrainGradient
          width="100%"
          height="100%"
          colors={palette.colors}
          colorBack={palette.colorBack}
          softness={0.7}
          intensity={0.15}
          noise={0.5}
          shape="wave"
          speed={1}
        />
      ) : null}
    </div>
  );
}
