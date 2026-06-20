"use client";

import { useSyncExternalStore } from "react";
import { GrainGradient } from "@paper-design/shaders-react";
import { Backlight } from "@/components/ui/backlight";

const GRADIENT_TOKENS = ["--primary", "--chart-5", "--secondary"] as const;
const BACK_TOKEN = "--foreground";

interface ResolvedPalette {
  colors: string[];
  colorBack: string;
}

function resolveToken(token: string): string {
  const raw = getComputedStyle(document.documentElement)
    .getPropertyValue(token)
    .trim();
  const canvas = document.createElement("canvas");
  canvas.width = 1;
  canvas.height = 1;
  const ctx = canvas.getContext("2d");
  if (!ctx || raw.length === 0) {
    return raw;
  }
  ctx.fillStyle = raw;
  ctx.fillRect(0, 0, 1, 1);
  const [r, g, b, a] = ctx.getImageData(0, 0, 1, 1).data;
  return `rgba(${r}, ${g}, ${b}, ${a / 255})`;
}

let cachedPalette: ResolvedPalette | null = null;

function subscribe(onChange: () => void): () => void {
  const observer = new MutationObserver(() => {
    cachedPalette = null;
    onChange();
  });
  observer.observe(document.documentElement, {
    attributes: true,
    attributeFilter: ["class", "style"],
  });
  return () => observer.disconnect();
}

function getPaletteSnapshot(): ResolvedPalette {
  if (cachedPalette === null) {
    cachedPalette = {
      colors: GRADIENT_TOKENS.map(resolveToken),
      colorBack: resolveToken(BACK_TOKEN),
    };
  }
  return cachedPalette;
}

function getServerPaletteSnapshot(): ResolvedPalette | null {
  return null;
}

export function HeroGrainGradient() {
  const palette = useSyncExternalStore(
    subscribe,
    getPaletteSnapshot,
    getServerPaletteSnapshot,
  );

  return (
    <Backlight>
      <div
        id="video"
        className="aspect-video w-full overflow-hidden rounded-lg border border-border"
      >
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
    </Backlight>
  );
}
