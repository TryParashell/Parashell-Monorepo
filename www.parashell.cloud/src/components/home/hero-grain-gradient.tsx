"use client";

import { Backlight } from "@/components/ui/backlight";
import { HeroVideo } from "@/components/home/hero-video";

const DEMO_VIDEO_SRC = "/ui-assets/videos/demo1.mp4";

export function HeroGrainGradient() {
  return (
    <Backlight>
      <div
        id="video"
        className="aspect-video w-full overflow-hidden rounded-sm border border-border"
      >
        <HeroVideo src={DEMO_VIDEO_SRC} />
      </div>
    </Backlight>
  );
}
