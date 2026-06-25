"use client";

import { Backlight } from "@/components/ui/backlight";
import { HeroVideo } from "@/components/home/hero-video";
import { useParallax } from "@/hooks/use-parallax";

const DEMO_VIDEO_SRC = "/ui-assets/videos/demo1.mp4";

export function HeroGrainGradient() {
  const { ref, offset } = useParallax<HTMLDivElement>(0.18);

  return (
    <Backlight>
      <div
        ref={ref}
        id="video"
        className="aspect-video w-full overflow-hidden rounded-sm border border-border"
        style={{ transform: `translate3d(0, ${offset}px, 0)` }}
      >
        <HeroVideo src={DEMO_VIDEO_SRC} />
      </div>
    </Backlight>
  );
}
