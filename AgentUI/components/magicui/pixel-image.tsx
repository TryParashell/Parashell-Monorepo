"use client";

import { useMemo } from "react";
import Image from "next/image";

import { cn } from "@/lib/utils";

type Grid = {
  rows: number;
  cols: number;
};

const DEFAULT_GRIDS: Record<string, Grid> = {
  "6x4": { rows: 4, cols: 6 },
  "8x8": { rows: 8, cols: 8 },
  "8x3": { rows: 3, cols: 8 },
  "4x6": { rows: 6, cols: 4 },
  "3x8": { rows: 8, cols: 3 },
};

type PredefinedGridKey = keyof typeof DEFAULT_GRIDS;

interface PixelImageProps {
  src: string;
  alt?: string;
  grid?: PredefinedGridKey;
  customGrid?: Grid;
  grayscaleAnimation?: boolean;
  pixelFadeInDuration?: number;
  maxAnimationDelay?: number;
  colorRevealDelay?: number;
  className?: string;
}

const MIN_GRID = 1;
const MAX_GRID = 16;

const isValidGrid = (grid?: Grid) => {
  if (!grid) return false;
  const { rows, cols } = grid;
  return (
    Number.isInteger(rows) &&
    Number.isInteger(cols) &&
    rows >= MIN_GRID &&
    cols >= MIN_GRID &&
    rows <= MAX_GRID &&
    cols <= MAX_GRID
  );
};

export const PixelImage = ({
  src,
  alt = "",
  grid = "6x4",
  grayscaleAnimation = true,
  pixelFadeInDuration = 1000,
  maxAnimationDelay = 1200,
  colorRevealDelay = 1300,
  customGrid,
  className,
}: PixelImageProps) => {
  const { rows, cols } = isValidGrid(customGrid)
    ? customGrid!
    : DEFAULT_GRIDS[grid];

  const pieces = useMemo(() => {
    const total = rows * cols;
    return Array.from({ length: total }, (_, index) => {
      const row = Math.floor(index / cols);
      const col = index % cols;

      const clipPath = `polygon(
        ${col * (100 / cols)}% ${row * (100 / rows)}%,
        ${(col + 1) * (100 / cols)}% ${row * (100 / rows)}%,
        ${(col + 1) * (100 / cols)}% ${(row + 1) * (100 / rows)}%,
        ${col * (100 / cols)}% ${(row + 1) * (100 / rows)}%
      )`;

      const seed = row * cols + col + 1;
      const noise = Math.abs(Math.sin(seed * 12.9898) * 43758.5453);
      const delay = (noise - Math.floor(noise)) * maxAnimationDelay;
      return {
        id: `${row}-${col}`,
        clipPath,
        delay,
      };
    });
  }, [rows, cols, maxAnimationDelay]);

  return (
    <div
      className={cn(
        "relative size-56 select-none sm:size-64 md:size-72",
        className,
      )}
    >
      {pieces.map((piece) => (
        <div
          key={piece.id}
          className="absolute inset-0"
          style={{
            clipPath: piece.clipPath,
            animation: `pixel-image-fade-in ${pixelFadeInDuration}ms ease-out ${piece.delay}ms both`,
          }}
        >
          <Image
            src={src}
            alt={alt}
            fill
            unoptimized
            sizes="(max-width: 768px) 100vw, 384px"
            className="rounded-lg object-cover"
            style={{
              animation: grayscaleAnimation
                ? `pixel-image-color-reveal ${pixelFadeInDuration}ms cubic-bezier(0.4, 0, 0.2, 1) ${colorRevealDelay}ms both`
                : undefined,
            }}
            draggable={false}
            onContextMenu={(event) => event.preventDefault()}
          />
        </div>
      ))}
    </div>
  );
};
