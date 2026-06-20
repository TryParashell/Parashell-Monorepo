"use client";

import { useSyncExternalStore } from "react";
import Link from "next/link";
import { LiquidMetal } from "@paper-design/shaders-react";
import { Copyright } from "lucide-react";

const BACK_TOKEN = "--background";
const TINT_TOKEN = "--primary";
const CURRENT_YEAR = new Date().getFullYear();

interface ResolvedColors {
  colorBack: string;
  colorTint: string;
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

let cachedColors: ResolvedColors | null = null;

function subscribe(onChange: () => void): () => void {
  const observer = new MutationObserver(() => {
    cachedColors = null;
    onChange();
  });
  observer.observe(document.documentElement, {
    attributes: true,
    attributeFilter: ["class", "style"],
  });
  return () => observer.disconnect();
}

function getColorsSnapshot(): ResolvedColors {
  if (cachedColors === null) {
    cachedColors = {
      colorBack: resolveToken(BACK_TOKEN),
      colorTint: resolveToken(TINT_TOKEN),
    };
  }
  return cachedColors;
}

function getServerColorsSnapshot(): ResolvedColors | null {
  return null;
}

export function SiteFooter() {
  const colors = useSyncExternalStore(
    subscribe,
    getColorsSnapshot,
    getServerColorsSnapshot,
  );

  return (
    <footer className="w-full px-g2 pt-g4">
      <div className="container">
        <div className="flex items-center justify-between">
          <p className="flex items-center gap-1.5">
            <Copyright className="size-4" aria-hidden="true" />
            {CURRENT_YEAR} Parashell
          </p>
          <nav className="flex items-center gap-2">
            <Link href="/legal/terms" className="footer-link">
              Terms
            </Link>
            <span aria-hidden="true">|</span>
            <Link href="/legal/privacy" className="footer-link">
              Privacy
            </Link>
            <span aria-hidden="true">|</span>
            <Link href="/legal/cookies" className="footer-link">
              Cookies
            </Link>
          </nav>
        </div>
        {colors ? (
          <LiquidMetal
            width="100%"
            height={300}
            image="/ui-assets/logos/logoShader.svg"
            colorBack={colors.colorBack}
            colorTint={colors.colorTint}
            shape={undefined}
            repetition={2}
            softness={0.1}
            shiftRed={0.3}
            shiftBlue={0.3}
            distortion={0.07}
            contour={0.4}
            angle={70}
            speed={0.4}
            scale={1.2}
            fit="contain"
          />
        ) : null}
      </div>
    </footer>
  );
}
