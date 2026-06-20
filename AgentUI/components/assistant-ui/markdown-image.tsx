"use client";

import Image from "next/image";

import { Backlight } from "@/components/magicui/backlight";

export function MarkdownImage({ src, alt }: { src?: string; alt?: string }) {
  if (!src) return null;
  return (
    <Backlight blur={24} className="my-2.5 w-fit">
      <Image
        src={src}
        alt={alt ?? ""}
        width={0}
        height={0}
        unoptimized
        sizes="(max-width: 768px) 100vw, 384px"
        className="h-auto w-full max-w-72 rounded-lg"
        draggable={false}
      />
    </Backlight>
  );
}
